import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowUpRight, CalendarClock, ChevronLeft, ChevronRight, ClipboardCheck, FileSpreadsheet,
  History as HistoryIcon, LayoutDashboard, Play, Radio, RefreshCw, Unplug
} from 'lucide-react'
import '@fontsource-variable/inter'
import './style.css'
import { date, done, simulation, useDetail, useSnapshot, type Review } from './api'
import { OrderLink, Resolve, ScheduleForm, Start } from './forms'
import { Empty, History, Intro, Results, Summary, Timeline } from './runs'

const pages = {
  panel: ['Genel bakış', LayoutDashboard],
  calismalar: ['Çalışmalar', HistoryIcon],
  inceleme: ['İnceleme', ClipboardCheck],
  zamanlama: ['Zamanlama', CalendarClock],
  raporlar: ['Raporlar', FileSpreadsheet]
} as const

function Reviews({ reviews, select }: { reviews: Review[], select: (id: number) => void }) {
  return <section className="card">
    <header className="row"><h2>Manuel inceleme</h2><span className="muted">{reviews.length} açık kayıt</span></header>
    {!reviews.length && <Empty>İnceleme bekleyen kayıt yok.</Empty>}
    <ul>{reviews.map(item => <li className="row review" key={item.id}>
      <div className="stack gap-1">
        <OrderLink no={item.order_no}/>
        <p>{item.reason}</p>
        <p className="muted">
          <a className="hover:underline" href={'#calismalar/' + item.run_id}>Çalışma #{item.run_id}</a>
          {' · ' + date(item.created_at)}
        </p>
      </div>
      <button className="btn compact" onClick={() => select(item.id)}>İncele<ChevronRight/></button>
    </li>)}</ul>
  </section>
}

function App() {
  const [route, setRoute] = useState(location.hash)
  const [start, setStart] = useState(false)
  const [review, setReview] = useState<number>()
  const { state, online, updated, offline, refresh } = useSnapshot()
  const [key, param] = route.slice(1).split('/')
  const page = Object.hasOwn(pages, key) ? key as keyof typeof pages : 'panel'
  const id = page === 'calismalar' && Number.isInteger(+param) && +param > 0 ? +param : undefined
  const home = page === 'panel'
  const active = state?.active_id != null
  const run = id ? state?.runs.find(r => r.id === id)
    : home ? state?.runs.find(r => r.id === state.active_id) ?? state?.runs[0] : undefined
  const { detail, error } = useDetail(id || run?.id, run ? done(run) : false)
  const selected = state?.reviews.find(r => r.id === review)
  const title = id ? 'Çalışma #' + id : pages[page][0]
  const close = () => { setStart(false); setReview(undefined) }
  function saved(runId?: number) {
    close()
    void refresh()
    if (runId) location.hash = 'calismalar/' + runId
  }
  useEffect(() => {
    function navigate() {
      setRoute(location.hash)
      close()
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', navigate)
    return () => window.removeEventListener('hashchange', navigate)
  }, [])
  useEffect(() => { document.title = title + ' · TextileRPA' }, [title])
  return <>
    <aside>
      <a href="#panel" className="brand"><img src="/dokuma.svg" alt=""/>Textile<span>RPA</span></a>
      <nav aria-label="Yönetim paneli">
        {Object.entries(pages).map(([key, [name, Icon]]) => <a key={key} href={'#' + key}
          aria-current={page === key ? 'page' : undefined}>
          <Icon/>{name}
          {key === 'inceleme' && !!state?.reviews.length && <b>{state.reviews.length}</b>}
        </a>)}
      </nav>
      <a className="simulation" target="_blank" rel="noreferrer" href={simulation + '/siparisler'}>
        Simülasyonu aç<ArrowUpRight/>
      </a>
    </aside>
    <main className="stack">
      <div className="row heading">
        <div>
          {id ? <a className="link" href="#calismalar"><ChevronLeft/>Çalışmalar</a>
            : <div className="flex items-center gap-2 muted connection">
              {offline ? <Unplug/> : <Radio className="text-teal-700"/>}
              {offline ? 'Bağlantı kesildi' : online ? 'Canlı bağlantı' : updated ? 'Son güncelleme ' + updated : 'Bağlanıyor…'}
            </div>}
          <h1>{title}</h1>
        </div>
        {active && id !== state?.active_id
          ? <a href={'#calismalar/' + state?.active_id} className="btn primary">Çalışmayı izle<ChevronRight/></a>
          : !active && (home || page === 'calismalar') &&
            <button className="btn primary" disabled={!state || offline} onClick={() => setStart(true)}>
              <Play/>Çalışma başlat
            </button>}
      </div>
      {offline && <div role="alert" className="row alert">
        {updated ? 'Son güncelleme · ' + updated : 'Sunucuya ulaşılamıyor.'}
        <button onClick={refresh} className="btn compact"><RefreshCw/>Yenile</button>
      </div>}
      {error && <p className="alert" role="alert">{error}</p>}
      {!state && !offline && <p role="status">Veriler yükleniyor…</p>}
      {state && <>
        {home && <>
          {run ? <div className="columns">
            <Summary run={run} refresh={refresh} home/>
            <Timeline detail={detail} brief/>
          </div> : <Intro/>}
          <div className="shortcuts">
            <a href="#inceleme" className="card">
              <span className="amber"><ClipboardCheck/></span>
              <div><h3>İnceleme</h3><p className="muted">{state.reviews.length} açık kayıt</p></div>
              <ChevronRight/>
            </a>
            <a href="#zamanlama" className="card">
              <span className="blue"><CalendarClock/></span>
              <div><h3>Zamanlama</h3><p className="muted">{state.schedule.enabled
                ? state.schedule.next_at ? 'Sıradaki · ' + date(state.schedule.next_at) : 'Etkin' : 'Kapalı'}</p></div>
              <ChevronRight/>
            </a>
          </div>
          <History runs={state.runs} mode="home"/>
        </>}
        {page === 'calismalar' && !id && <History runs={state.runs}/>}
        {id && (run || detail) && <>
          <Summary run={run ?? detail!} refresh={refresh} home={false}/>
          <div className="columns">
            {detail && <Results key={detail.id} detail={detail}/>}
            <Timeline key={id} detail={detail}/>
          </div>
        </>}
        {id && !error && !run && !detail && <p role="status">Çalışma yükleniyor…</p>}
        {page === 'raporlar' && <History runs={state.runs} mode="reports"/>}
        {page === 'inceleme' && <Reviews reviews={state.reviews} select={setReview}/>}
        {page === 'zamanlama' && <ScheduleForm schedule={state.schedule} refresh={refresh}/>}
        {start && <Start close={close} saved={saved}/>}
        {selected && <Resolve close={close} saved={saved} review={selected} blocked={active}/>}
      </>}
    </main>
  </>
}

createRoot(document.getElementById('root')!).render(<App/>)
