import { useState, type ReactNode } from 'react'
import {
  Activity, ArrowRight, Check, ChevronRight, CircleAlert, CircleCheck, CircleDashed,
  CirclePause, CircleX, Clock3, Download, FileText, Image, Landmark, LoaderCircle,
  PackageCheck, Pause, Play, Search, ShoppingBag, Truck, XCircle
} from 'lucide-react'
import { api, causes, date, done, pace, scope, simulation, speed, type Item, type Run, type RunDetail } from './api'
import { OrderLink } from './forms'

const statuses = {
  queued: [Clock3, 'Sırada', 'gray'],
  running: [LoaderCircle, 'Çalışıyor', 'blue'],
  paused: [CirclePause, 'Duraklatıldı', 'amber'],
  completed: [CircleCheck, 'Tamamlandı', 'green'],
  failed: [XCircle, 'Başarısız', 'red']
} as const
const outcomes = {
  shipped: [Truck, 'Gönderildi', 'green'],
  review: [Search, 'İnceleme', 'amber'],
  waiting: [Clock3, 'Bekliyor', 'blue'],
  cancelled: [CircleDashed, 'İptal', 'gray'],
  error: [CircleAlert, 'Hata', 'red']
} as const

function Badge({ status }: { status: Run['status'] | Item['status'] }) {
  const [Icon, name, tone] = { ...statuses, ...outcomes }[status]
  return <span className={'badge ' + tone}><Icon className={status === 'running' ? 'animate-spin' : ''}/>{name}</span>
}

function Excel({ id }: { id: number }) {
  return <a href={'/api/runs/' + id + '/report.xlsx'} aria-label={'Excel indir #' + id} className="btn compact">
    <Download/>Excel
  </a>
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty"><CircleDashed/>{children}</div>
}

export function Intro() {
  return <section className="card intro stack">
    <div>
      <h2>Sipariş hazırlama</h2>
      <p className="muted mt-1">İlk çalışmayı başlattığında robotun adımlarını buradan takip edebilirsin.</p>
    </div>
    <ol className="flow">{([
      [ShoppingBag, 'Sipariş'], [Landmark, 'Ödeme'], [PackageCheck, 'Stok'], [FileText, 'Fatura'], [Truck, 'Kargo']
    ] as const).map(([Icon, name]) => <li key={name}><span><Icon/></span>{name}</li>)}</ol>
  </section>
}

function RunControl({ run, refresh }: { run: Run, refresh: () => void }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const resume = run.status === 'paused'
  if (done(run)) return <Excel id={run.id}/>
  return <div>
    <button className="btn compact" disabled={busy} onClick={async () => {
      setError('')
      setBusy(true)
      try {
        await api('runs/' + run.id + (resume ? '/resume' : '/pause'), 'POST')
        await refresh()
      } catch (e) {
        setError((e as Error).message)
      } finally {
        setBusy(false)
      }
    }}>{resume ? <><Play/>Devam ettir</> : <><Pause/>Duraklat</>}</button>
    {error && <p className="alert" role="alert">{error}</p>}
  </div>
}

export function Summary({ run, refresh, home }: { run: Run, refresh: () => void, home: boolean }) {
  const percent = run.total ? Math.min(100, Math.round(run.processed * 100 / run.total)) : 0
  return <section className="card summary">
    <header className="row">
      <div className="flex flex-wrap items-center gap-3">
        <h2>{home ? done(run) ? 'Son çalışma' : 'Aktif çalışma' : 'Çalışma özeti'}</h2>
        <Badge status={run.status}/>
      </div>
      <RunControl key={run.id} run={run} refresh={refresh}/>
    </header>
    <div className="progress">
      <div className="ring" aria-label={'İlerleme %' + percent}>
        <svg viewBox="0 0 100 100" fill="none" strokeWidth="8" aria-hidden="true">
          <circle cx="50" cy="50" r="45" stroke="#e8eef2"/>
          <circle cx="50" cy="50" r="45" stroke="currentColor" pathLength="100"
            strokeDasharray={percent + ' 100'} strokeLinecap={percent ? 'round' : 'butt'}/>
        </svg>
        <strong>%{percent}</strong>
      </div>
      <div className="min-w-0">
        <p className="muted">#{run.id} · {scope(run)}{pace(run) && ' · ' + pace(run)}</p>
        <h3>{run.total || done(run) ? run.processed + ' / ' + run.total + ' sipariş işlendi' : 'Siparişler bekleniyor'}</h3>
        <p className={run.status === 'failed' ? 'text-red-800' : 'muted'}>{run.message || date(run.created_at)}</p>
      </div>
    </div>
    <dl className="counts">{(Object.keys(outcomes) as Item['status'][]).map(key => {
      const [Icon, label, tone] = outcomes[key]
      return <div key={key}><dt>{label}</dt><dd><span className={tone}><Icon/></span>
        {run[key === 'error' ? 'errors' : key]}</dd></div>
    })}</dl>
    {home && <a href={'#calismalar/' + run.id} className="link pt-4">Siparişleri ve adımları gör<ArrowRight/></a>}
    {!home && <p className="muted pt-4">Başlangıç · {date(run.created_at)}
      {run.finished_at && '   /   Bitiş · ' + date(run.finished_at)}</p>}
  </section>
}

export function Timeline({ detail, brief = false }: { detail?: RunDetail, brief?: boolean }) {
  const events = detail?.events.slice(brief ? -4 : 0).reverse()
  return <section className="card timeline">
    <header className="row">
      <h2>{brief ? 'Son adımlar' : 'İşlem günlüğü'}</h2>
      <Activity className="text-teal-700"/>
    </header>
    {!events?.length ? <Empty>{detail ? 'Henüz adım yok.' : 'Adımlar yükleniyor…'}</Empty>
    : <ol>{events.map(event => {
      const Icon = event.level === 'error' ? CircleX : event.level === 'warning' ? CircleAlert : Check
      return <li key={event.id}>
        <span className={event.level === 'error' ? 'red' : event.level === 'warning' ? 'amber' : 'green'}><Icon/></span>
        <div className="min-w-0">
          <div className="flex items-center gap-2 muted">
            <time>{date(event.at, true)}</time>{event.order_no && <OrderLink no={event.order_no}/>}
          </div>
          <p>{event.message}</p>
          {event.has_screenshot && <a className="link" target="_blank" rel="noreferrer"
            href={'/api/runs/' + detail!.id + '/events/' + event.id + '/screen.png'}><Image/>Hata görüntüsü</a>}
        </div>
      </li>
    })}</ol>}
  </section>
}

export function Results({ detail }: { detail: RunDetail }) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('')
  const items = detail.items.filter(item => (!filter || item.status === filter) &&
    item.order_no.includes(query.trim().toUpperCase()))
  const processed = detail.items.length
  const person = detail.review + detail.errors
  return <section className="card results">
    <header className="row"><h2>Sipariş sonuçları</h2><span className="muted">{items.length} sipariş</span></header>
    {processed > 0 && <p className="muted mt-1">
      İnsan gereken · {person} / {processed} · %{Math.round(person * 100 / processed)}
      {detail.causes.map(({ cause, count }) => ' · ' + causes[cause] + ' ' + count).join('')}
    </p>}
    <div className="flex gap-2 my-4">
      <input type="search" aria-label="Sipariş ara" placeholder="Sipariş ara" value={query}
        onChange={e => setQuery(e.target.value)}/>
      <select aria-label="Sonuç filtresi" value={filter} onChange={e => setFilter(e.target.value)}>
        <option value="">Tümü</option>
        {Object.entries(outcomes).map(([key, [,name]]) => <option key={key} value={key}>{name}</option>)}
      </select>
    </div>
    {!items.length && <Empty>{detail.items.length ? 'Eşleşme bulunamadı.' : 'Henüz sonuç yok.'}</Empty>}
    <ul>{items.map(item => <li className="stack gap-2" key={item.order_no}>
      <div className="row"><OrderLink no={item.order_no}/>
        <span className="flex items-center gap-2">
          {item.cause && <span className="muted">{causes[item.cause]}</span>}<Badge status={item.status}/>
        </span>
      </div>
      <p>{item.message}</p>
      {item.invoice && <p className="muted">Fatura · {item.invoice}</p>}
      {item.tracking && <a href={simulation + '/kargo?no=' + item.order_no} className="link"
        target="_blank" rel="noreferrer"><Truck/>Kargo ve PDF etiketi<ArrowRight/></a>}
    </li>)}</ul>
  </section>
}

export function History({ runs, mode = 'all' }: { runs: Run[], mode?: 'home' | 'all' | 'reports' }) {
  const report = mode === 'reports'
  const home = mode === 'home'
  const rows = home ? runs.slice(0, 4) : report ? runs.filter(done) : runs
  return <section className="card history">
    <header className="row">
      <h2>{report ? 'Excel raporları' : home ? 'Son çalışmalar' : 'Çalışma geçmişi'}</h2>
      {home && rows.length > 0 && <a className="link" href="#calismalar">Tümünü gör<ArrowRight/></a>}
      {report && <a className="btn compact" href="/api/reports/daily.xlsx"><Download/>Günlük özet</a>}
    </header>
    {report && <p className="muted">Günlük özet, bugün ilk kez kaydedilen paketleri ve gecikmiş havaleleri içerir.</p>}
    {!rows.length ? <Empty>{report ? 'Henüz indirilebilir rapor yok.' : 'Henüz çalışma yok.'}</Empty>
    : <ul>{rows.map(run => <li key={run.id}>
      <a className="record" href={'#calismalar/' + run.id}>
        <div><strong>#{run.id} · {scope(run)}</strong><p className="muted">{date(run.created_at)}</p></div>
        <span className="muted source">{run.source === 'schedule' ? 'Zamanlanmış' : 'Manuel'}{run.step_delay_ms ? ' · ' + speed(run.step_delay_ms) : ''}</span>
        <span className="muted quantity">{run.processed}/{run.total} sipariş</span>
        <Badge status={run.status}/>
        {!report && <ChevronRight className="muted"/>}
      </a>
      {report && <Excel id={run.id}/>}
    </li>)}</ul>}
  </section>
}
