import asyncio
from contextlib import suppress
from datetime import date, datetime
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import store
from .report import ISTANBUL, daily_workbook, workbook

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
BUSY = "Başka bir çalışma açık. Önce onu tamamlayın."
ORDER = r"^SIP-[0-9]{4}$"


def local_origin(headers):
    origin = headers.get("origin")
    return not origin or urlsplit(origin).hostname in {"localhost", "127.0.0.1"}


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method != "GET" and not local_origin(request.headers):
        return Response(status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


class Start(BaseModel):
    scope: str = Field(default="all", pattern=r"^(all|SIP-[0-9]{4})$")
    pause_after_invoice: bool = False
    step_delay_ms: int = Field(default=0, ge=0, le=3000)


class Schedule(BaseModel):
    enabled: bool
    minutes: int = Field(ge=1, le=1440)


class Decision(BaseModel):
    order_no: str | None = Field(default=None, pattern=ORDER)
    note: str = Field(min_length=1, max_length=500)
    reject: bool = False


@app.get("/api/health")
def health():
    with store.database() as db:
        db.execute("SELECT id FROM schedule").fetchone()
    return {"status": "ok"}


@app.get("/api/state")
def state():
    return store.snapshot()


@app.websocket("/ws")
async def live(ws: WebSocket):
    if not local_origin(ws.headers):
        await ws.close(code=1008)
        return
    await ws.accept()
    with suppress(WebSocketDisconnect, OSError):
        while True:
            data = await run_in_threadpool(store.snapshot)
            await ws.send_json(jsonable_encoder(data))
            await asyncio.sleep(1)


@app.post("/api/runs", status_code=202)
def start(request: Start):
    if request.pause_after_invoice and request.scope == "all":
        raise HTTPException(422, "Kesinti deneyi için tek sipariş seçin.")
    with store.database() as db:
        run_id = store.enqueue(db, request.scope, "manual", request.pause_after_invoice,
                               step_delay=request.step_delay_ms)
        if not run_id:
            raise HTTPException(409, BUSY)
        return store.summary(db, run_id)


def load(run_id, *, full=False):
    with store.database() as db:
        data = store.details(db, run_id, full=full)
        if not data:
            raise HTTPException(404, "Çalışma bulunamadı.")
        return data


@app.get("/api/runs/{run_id}")
def run(run_id: int):
    return load(run_id)


def transition(run_id, current, target, message):
    with store.database() as db:
        result = db.execute("""
            UPDATE runs SET status=%s,message=%s
            WHERE id=%s AND status=ANY(%s) RETURNING id
        """, (target, message, run_id, current)).fetchone()
        if not result:
            raise HTTPException(409, "Çalışmanın durumu bu işleme uygun değil.")
        store.event(db, run_id, message)
        return store.summary(db, run_id)


@app.post("/api/runs/{run_id}/pause")
def pause(run_id: int):
    return transition(run_id, ["queued", "running"], "paused", "Operatör duraklattı.")


@app.post("/api/runs/{run_id}/resume")
def resume(run_id: int):
    return transition(run_id, ["paused"], "queued", "Devam etmek üzere sıraya alındı.")


@app.put("/api/schedule")
def set_schedule(schedule: Schedule):
    with store.database() as db:
        return db.execute("""
            UPDATE schedule SET enabled=%s, minutes=%s,
            next_at=CASE WHEN %s THEN now()+%s*interval '1 minute' END
            RETURNING enabled,minutes,next_at
        """, (schedule.enabled, schedule.minutes, schedule.enabled, schedule.minutes)).fetchone()


@app.post("/api/reviews/{review_id}/resolve")
def resolve(review_id: int, decision: Decision):
    note = decision.note.strip()
    if not note:
        raise HTTPException(422, "Karar gerekçesi girin.")
    with store.database() as db:
        case = db.execute("SELECT * FROM reviews WHERE id=%s AND resolved_at IS NULL FOR UPDATE",
                          (review_id,)).fetchone()
        if not case:
            raise HTTPException(409, "İnceleme zaten kapatılmış veya bulunamadı.")
        followup = None
        if decision.reject:
            if not case["movement"] or decision.order_no:
                raise HTTPException(422, "Yalnızca banka hareketi önerisi reddedilebilir.")
            # A run that already read the old decision could open the same review again.
            if db.execute("SELECT 1 FROM runs WHERE status=ANY(%s)", (list(store.ACTIVE),)).fetchone():
                raise HTTPException(409, BUSY)
        elif case["candidates"] or decision.order_no:
            if decision.order_no not in case["candidates"]:
                raise HTTPException(422, "Listeden bir sipariş seçin.")
            followup = store.enqueue(db, decision.order_no, "manual", dataset=case["dataset"],
                                     approved_ref=case["movement"])
            if not followup:
                raise HTTPException(409, BUSY)
        db.execute("""
            UPDATE reviews SET note=%s,chosen_order=%s,resolved_at=now(),followup=%s,rejected=%s WHERE id=%s
        """, (note, decision.order_no, followup, decision.reject, review_id))
        label = f"Operatör kararı · {case['movement']} reddedildi · " if decision.reject else "Operatör kararı · "
        store.event(db, case["run_id"], label + note, decision.order_no or case["order_no"])
    return {"ok": True, "run_id": followup}


@app.get("/api/runs/{run_id}/events/{event_id}/screen.png")
def screenshot(run_id: int, event_id: int):
    with store.database() as db:
        row = db.execute("SELECT screenshot FROM events WHERE run_id=%s AND id=%s",
                         (run_id, event_id)).fetchone()
    if not row or not row["screenshot"]:
        raise HTTPException(404, "Görüntü bulunamadı.")
    return Response(row["screenshot"], media_type="image/png")


@app.get("/api/runs/{run_id}/report.xlsx")
def report(run_id: int):
    data = load(run_id, full=True)
    return excel(workbook(data), str(run_id))


@app.get("/api/reports/daily.xlsx")
def daily(day: date | None = None):
    day = day or datetime.now(ISTANBUL).date()
    with store.database() as db:
        records = store.daily_records(db, day)
        causes = store.daily_causes(db, day)
    return excel(daily_workbook(day, records, causes), day.isoformat())


def excel(content, suffix):
    return Response(content, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="TextileRPA-{suffix}.xlsx"'})
