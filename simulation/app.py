import hmac
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from zoneinfo import ZoneInfo

from functools import partial

from fastapi import FastAPI, Form, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.trustedhost import TrustedHostMiddleware
from sqlalchemy import func, select
from sqlalchemy.exc import NoResultFound

from . import demo, seed
from .db import Cancellation, Invoice, Movement, Order, Session, Shipment, Transfer
from .label import shipping_label

ROOT = Path(__file__).parent
KEY = secrets.token_bytes(32)
ISTANBUL = ZoneInfo("Europe/Istanbul")
templates = Jinja2Templates(directory=ROOT / "templates")
templates.env.filters["money"] = lambda value: f"{value:,.2f}".translate(str.maketrans(".,", ",.")) + " TL"
templates.env.filters["local_time"] = lambda value: value.astimezone(ISTANBUL).strftime("%H:%M")


@asynccontextmanager
async def lifespan(app):
    demo.initialize()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver", "simulation"])
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


def token(cookie, scenario):
    return hmac.digest(KEY, f"{cookie}:{scenario}".encode(), "sha256").hex()


def render(request, page, *, error=None, status=200):
    cookie = request.cookies.get("demo_session") or secrets.token_urlsafe()
    with Session() as db:
        number = request.query_params.get("no")
        try:
            order, stock, invoice = demo.current(db, number)
        except NoResultFound:
            raise HTTPException(404, "Sipariş bulunamadı.") from None
        context = {
            "page": page, "order": order, "stock": stock.available, "store": stock.store,
            "invoice": invoice, "csrf_token": token(cookie, order.scenario),
            "dataset": order.scenario.hex[:12], "notice": error, "error": bool(error),
        }
        if page == "siparisler":
            context["sizes"] = seed.SIZES
            context["orders"] = db.execute(
                select(Order, Invoice.number, Shipment.tracking)
                .outerjoin(Invoice, Invoice.order_number == Order.number)
                .outerjoin(Shipment, Shipment.order_number == Order.number)
                .order_by(Order.number)
            ).all()
        elif page == "banka":
            context["movements"] = db.scalars(select(Movement).order_by(Movement.ref)).all()
        elif page == "erp":
            context["cancelled"] = db.get(Cancellation, order.number)
            context["transfer"] = db.get(Transfer, order.number)
            context["incoming"] = db.scalar(
                select(Movement.ref).where(Movement.order_no == order.number).limit(1)
            )
        elif page == "kargo":
            context["shipment"] = db.get(Shipment, order.number)
        response = templates.TemplateResponse(
            request=request,
            name="panel.html" if page in ("magaza", "erp") else page + ".html",
            context=context,
            status_code=status,
        )
    response.set_cookie("demo_session", cookie, httponly=True, samesite="strict")
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; form-action 'self'"
    return response


@app.get("/")
def home():
    return RedirectResponse("/magaza")


@app.get("/health")
def health():
    with Session() as db:
        demo.current(db)
    return {"status": "ok"}


@app.get("/magaza")
def shop(request: Request):
    return render(request, "magaza")


@app.get("/erp")
def erp(request: Request):
    return render(request, "erp")


@app.get("/siparisler")
def orders(request: Request):
    return render(request, "siparisler")


@app.get("/banka")
def bank(request: Request):
    return render(request, "banka")


@app.get("/kargo")
def cargo(request: Request):
    return render(request, "kargo")


@app.get("/kargo/etiket")
def label(no: str):
    with Session() as db:
        shipment = db.get(Shipment, no)
        if shipment is None:
            raise HTTPException(404, "Gönderi henüz oluşturulmadı.")
        order, _, invoice = demo.current(db, no)
        return Response(shipping_label(order, shipment, invoice), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{shipment.tracking}.pdf"',
                                 "Cache-Control": "no-store"})


def perform(request, csrf_token, operation, page):
    cookie = request.cookies.get("demo_session")
    number = request.query_params.get("no")
    try:
        with Session.begin() as db:
            if request.url.path == "/demo/sifirla":
                db.execute(select(func.pg_advisory_xact_lock(demo.DATASET_LOCK)))
            order, stock, invoice = demo.current(db, number, locked=True)
            if not cookie or not hmac.compare_digest(
                csrf_token.encode(), token(cookie, order.scenario).encode()
            ):
                raise StaleForm
            operation(db, order, stock, invoice)
    except NoResultFound:
        raise HTTPException(404, "Sipariş bulunamadı.") from None
    except StaleForm:
        return render(request, page, status=403, error="Bu formun süresi doldu. Güncel siparişi kontrol edin.")
    except demo.RuleError as exc:
        return render(request, page, status=409, error=str(exc))
    target = f"/{page}" if not number else f"/{page}?no={number}"
    return RedirectResponse(target, status_code=303)


class StaleForm(Exception):
    pass


@app.post("/erp/fatura")
def issue_invoice(request: Request, csrf_token: str = Form("")):
    return perform(request, csrf_token, demo.issue, "erp")


@app.post("/magaza/hazir")
def ready(request: Request, csrf_token: str = Form("")):
    return perform(request, csrf_token, demo.mark_ready, "magaza")


@app.post("/demo/sifirla")
def reset(request: Request, csrf_token: str = Form(""), count: int | None = Form(None)):
    page = "magaza" if count is None else "siparisler"
    operation = partial(demo.reset, count=20 if count is None else count)
    return perform(request, csrf_token, operation, page)


@app.post("/magaza/odeme")
def payment(request: Request, csrf_token: str = Form(""), movement: str = Form("")):
    return perform(request, csrf_token, partial(demo.confirm_payment, movement=movement), "magaza")


@app.post("/erp/iptal")
def cancel(request: Request, csrf_token: str = Form("")):
    return perform(request, csrf_token, demo.cancel, "erp")


@app.post("/erp/transfer")
def transfer(request: Request, csrf_token: str = Form("")):
    return perform(request, csrf_token, demo.transfer, "erp")


@app.post("/kargo/gonder")
def ship(request: Request, csrf_token: str = Form("")):
    return perform(request, csrf_token, demo.ship, "kargo")
