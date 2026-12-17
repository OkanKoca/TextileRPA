import { useEffect, useRef, useState, type ReactNode } from 'react'
import { ArrowUpRight, Boxes, Check, Clock3, ClipboardCheck, Package, Play, X } from 'lucide-react'
import { api, causes, date, seconds, simulation, speeds, type Review, type Run, type Schedule } from './api'

export function OrderLink({ no }: { no: string }) {
  return <a className="link" target="_blank" rel="noreferrer"
    href={simulation + '/magaza?no=' + encodeURIComponent(no)}>{no}<ArrowUpRight size={14}/></a>
}

function useAction() {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(action: () => Promise<void>) {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return { busy, submit, error }
}

interface DialogProps {
  title: string
  close: () => void
  onSave: () => Promise<void>
  button: ReactNode
  children: ReactNode
  disabled?: boolean
}

function Dialog({ title, close, onSave, button, children, disabled }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null)
  const { busy, submit, error } = useAction()
  useEffect(() => {
    const modal = ref.current!
    modal.showModal()
    return () => modal.close()
  }, [])
  return <dialog ref={ref} aria-labelledby="dialog-title" onCancel={e => {
    e.preventDefault()
    if (!busy) close()
  }}>
    <form onSubmit={e => { e.preventDefault(); void submit(onSave) }}>
      <header className="row"><h2 id="dialog-title">{title}</h2>
        <button type="button" aria-label="Kapat" disabled={busy} onClick={close}><X/></button>
      </header>
      <fieldset disabled={busy} className="stack">{children}</fieldset>
      {error && <p role="alert" className="alert">{error}</p>}
      <footer className="flex justify-end gap-2">
        <button type="button" className="btn" onClick={close} disabled={busy}>Vazgeç</button>
        <button className="btn primary" disabled={busy || disabled}>{busy ? 'Kaydediliyor…' : button}</button>
      </footer>
    </form>
  </dialog>
}

type Actions = { close: () => void, saved: (id?: number) => void }

export function Start({ close, saved }: Actions) {
  const [single, setSingle] = useState(false)
  const [number, setNumber] = useState('')
  const [pause, setPause] = useState(false)
  const [delay, setDelay] = useState(0)
  return <Dialog title="Yeni çalışma" close={close} button={<><Play/>Başlat</>}
    onSave={async () => {
      const run = await api<Run>('runs', 'POST', {
        scope: single ? number.trim().toUpperCase() : 'all',
        ...(single && pause ? { pause_after_invoice: true } : {}),
        step_delay_ms: delay
      })
      saved(run.id)
    }}>
    <div className="grid grid-cols-2 gap-3">
      <button type="button" className="choice" aria-pressed={!single} onClick={() => setSingle(false)}>
        <Boxes/>Tüm siparişler
      </button>
      <button type="button" className="choice" aria-pressed={single} onClick={() => setSingle(true)}>
        <Package/>Tek sipariş
      </button>
    </div>
    {single && <>
      <label>Sipariş numarası
        <input required pattern="SIP-[0-9]{4}" title="SIP- ve dört rakam" placeholder="SIP-1001" value={number}
          onChange={e => setNumber(e.target.value.toUpperCase())}/>
      </label>
      <label className="check"><input type="checkbox" checked={pause}
        onChange={e => setPause(e.target.checked)}/>Faturadan sonra duraklat</label>
    </>}
    <label>Robot hızı
      <select value={delay} onChange={e => setDelay(Number(e.target.value))}>
        {speeds.map(([ms, label]) => <option key={ms} value={ms}>{label}</option>)}
      </select>
    </label>
    {delay > 0 && <p className="muted">Her işlem kaydından sonra {seconds(delay)} beklenir. Sonuç değişmez, süre ölçümlerinde bu çalışmayı kullanma.</p>}
    <a className="link" target="_blank" rel="noreferrer" href={simulation + '/siparisler'}>
      Simülasyondaki siparişleri gör<ArrowUpRight/>
    </a>
  </Dialog>
}

export function Resolve({ review, close, saved, blocked }: Actions & { review: Review, blocked: boolean }) {
  const [selected, select] = useState('')
  const [note, setNote] = useState('')
  const match = review.candidates.length > 0
  const reject = selected === 'none'
  return <Dialog title="Manuel inceleme" close={close} onSave={async () => {
    const result = await api<{run_id: number | null}>('reviews/' + review.id + '/resolve', 'POST',
      reject ? { reject: true, note: note.trim() } : { order_no: selected || null, note: note.trim() })
    saved(result.run_id ?? undefined)
  }} button={<><ClipboardCheck/>{reject ? 'Hareketi reddet' : match ? 'Eşleştir ve başlat' : 'Kaydı kapat'}</>}
    disabled={!note.trim() || (match && (!selected || blocked))}>
    <div className="stack gap-1"><OrderLink no={review.order_no}/>
      {review.cause && <p className="muted">Neden · {causes[review.cause]}</p>}<p>{review.reason}</p>
      {review.movement && <p className="muted">Hareket · {review.movement}</p>}
    </div>
    {match && <>
      <p>Yalnızca doğruladığın siparişi seç. Hareket hiçbirine ait değilse reddet. Kanıt yoksa incelemeyi açık bırak.</p>
      <div className="grid gap-2">{review.candidates.map(no =>
        <div className="row candidate" key={no}>
          <label className="check"><input type="radio" name="order" value={no}
            checked={selected === no} onChange={() => select(no)}/>{no}</label>
          <a className="link" target="_blank" rel="noreferrer"
            href={simulation + '/magaza?no=' + encodeURIComponent(no)}>Siparişi gör<ArrowUpRight/></a>
        </div>
      )}
        {review.movement && <div className="row candidate">
          <label className="check"><input type="radio" name="order" value="none"
            checked={reject} onChange={() => select('none')}/>Hiçbiri · Hareket bu siparişlere ait değil</label>
        </div>}
      </div>
      {blocked && <p className="muted">Karar için aktif çalışmanın bitmesini bekle.</p>}
    </>}
    <label>Çözüm notu
      <textarea rows={3} value={note} required maxLength={500} placeholder="Kararının gerekçesini yaz"
        onChange={e => setNote(e.target.value)}/>
    </label>
  </Dialog>
}

export function ScheduleForm({ schedule, refresh }: { schedule: Schedule, refresh: () => void }) {
  const [draft, setDraft] = useState<{ enabled: boolean, minutes: string }>()
  const [saved, setSaved] = useState(false)
  const { busy, error, submit } = useAction()
  const value = draft ?? { enabled: schedule.enabled, minutes: String(schedule.minutes) }
  const change = (update: Partial<typeof value>) => {
    setSaved(false)
    setDraft({ ...value, ...update })
  }
  return <form className="card stack form" onSubmit={e => {
    e.preventDefault()
    void submit(async () => {
      await api('schedule', 'PUT', { enabled: value.enabled, minutes: Number(value.minutes) })
      await refresh()
      setDraft(undefined)
      setSaved(true)
    })
  }}>
    <div className="row">
      <div><h2>Otomatik çalışma</h2><p className="muted">Her çalışmada tüm siparişler taranır.</p></div>
      <button className="toggle" type="button" role="switch" aria-label="Otomatik çalışma"
        aria-checked={value.enabled} disabled={busy} onClick={() => change({ enabled: !value.enabled })}/>
    </div>
    <label>Çalışma aralığı (dakika)
      <input type="number" min="1" max="1440" required disabled={busy} value={value.minutes}
        onChange={e => change({ minutes: e.target.value })}/>
    </label>
    <p className="flex items-center gap-2 muted"><Clock3/>{schedule.enabled && schedule.next_at
      ? 'Sıradaki çalışma · ' + date(schedule.next_at) + ' (TSİ)' : 'Planlanmış çalışma yok'}</p>
    {error && <p className="alert" role="alert">{error}</p>}
    <div className="row">
      <button className="btn primary" disabled={busy || !draft}>Kaydet</button>
      {saved && <span className="link" role="status"><Check/>Kaydedildi</span>}
    </div>
  </form>
}
