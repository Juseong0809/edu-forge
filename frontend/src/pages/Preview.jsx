import { useState, useEffect, useRef, useCallback } from 'react'
import { useParams, Link } from 'react-router-dom'
import s from './Preview.module.css'

const STAGES = [
  { key: 'preprocessing', label: 'PDF 분석 (OCR / 텍스트 추출)' },
  { key: 'validating',    label: '국제 표준 대조 검증' },
  { key: 'enriching',     label: '학술 논문 검색 및 보강' },
  { key: 'generating',    label: '교육용 콘텐츠 생성' },
  { key: 'rendering',     label: 'HTML 렌더링' },
]
const ORDER = STAGES.map(s => s.key).concat('completed')

export default function Preview() {
  const { jobId } = useParams()
  const [status, setStatus] = useState('loading')
  const [progress, setProgress] = useState('')
  const [error, setError] = useState('')
  const [title, setTitle] = useState('Loading...')
  const frameRef = useRef(null)

  const poll = useCallback(async () => {
    try {
      const r = await fetch(`/api/status/${jobId}`)
      if (!r.ok) { setStatus('error'); setError('Job not found'); return }
      const d = await r.json()
      setStatus(d.status)
      setProgress(d.progress || '')
      if (d.error) setError(d.error)
      if (d.status !== 'completed' && d.status !== 'failed') {
        setTimeout(poll, 1500)
      }
    } catch { setTimeout(poll, 3000) }
  }, [jobId])

  useEffect(() => { poll() }, [poll])

  const onFrameLoad = () => {
    try {
      const doc = frameRef.current?.contentDocument || frameRef.current?.contentWindow?.document
      const t = doc?.title?.replace(' — EduForge', '')
      if (t) setTitle(t)
    } catch {}
  }

  const currentIdx = ORDER.indexOf(status)
  const done = status === 'completed'
  const failed = status === 'failed'

  return (
    <div className={s.root}>
      <nav className={s.topbar}>
        <Link to="/" className={s.backBtn}>&larr;</Link>
        <Link to="/" className={s.tbLogo}><span>EduForge</span></Link>
        <span className={s.sep}>/</span>
        <span className={s.tbTitle}>{done ? title : progress || status}</span>
        <span className={`${s.tbBadge} ${done ? s.badgeOk : failed ? s.badgeFail : s.badgeLoad}`}>
          {status === 'loading' ? 'loading' : status}
        </span>
        <div className={s.tbRight}>
          {done && (
            <>
              <a href={`/api/preview/${jobId}`} target="_blank" rel="noreferrer" className={s.tbBtn}>&nearr; New Tab</a>
              <a href={`/api/download/${jobId}`} className={`${s.tbBtn} ${s.tbBtnPrimary}`}>&darr; Download</a>
            </>
          )}
        </div>
      </nav>

      {!done && !failed && (
        <div className={s.loading}>
          <div className={s.spinner} />
          <div className={s.msg}>교육용 HTML 생성 중...</div>
          <div className={s.stages}>
            {STAGES.map((st, i) => {
              const stageIdx = ORDER.indexOf(st.key)
              const isDone = stageIdx < currentIdx
              const isActive = stageIdx === currentIdx
              return (
                <div key={st.key} className={`${s.stg} ${isDone ? s.stgDone : ''} ${isActive ? s.stgActive : ''}`}>
                  <span className={s.stgIcon}>{isDone ? '✔' : isActive ? '●' : '○'}</span>
                  {st.label}
                </div>
              )
            })}
          </div>
        </div>
      )}

      {failed && (
        <div className={s.errState}>
          <div className={s.errIcon}>⚠</div>
          <div className={s.errMsg}>{error}</div>
          <Link to="/" className={s.errLink}>&larr; 돌아가기</Link>
        </div>
      )}

      {done && (
        <iframe
          ref={frameRef}
          className={s.frame}
          src={`/api/preview/${jobId}`}
          onLoad={onFrameLoad}
        />
      )}
    </div>
  )
}
