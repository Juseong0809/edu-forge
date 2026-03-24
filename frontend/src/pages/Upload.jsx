import { useState, useCallback, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { useEffect } from 'react'
import s from './Upload.module.css'

export default function Upload() {
  const nav = useNavigate()
  const inputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [drag, setDrag] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const [jobs, setJobs] = useState([])

  useEffect(() => {
    fetch('/api/jobs').then(r => r.json()).then(d => {
      setJobs(Object.entries(d).reverse())
    }).catch(() => {})
  }, [])

  const pick = useCallback((f) => {
    if (f && f.name.toLowerCase().endsWith('.pdf')) {
      setFile(f)
      setError('')
    }
  }, [])

  const submit = async () => {
    if (!file || uploading) return
    setUploading(true)
    setError('')
    const form = new FormData()
    form.append('file', file)
    try {
      const res = await fetch('/api/generate', { method: 'POST', body: form })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Upload failed')
      nav(`/preview/${data.job_id}`)
    } catch (e) {
      setError(e.message)
      setUploading(false)
    }
  }

  return (
    <div className={s.wrap}>
      <header className={`glass ${s.hero}`}>
        <div className={s.heroInner} />
        <div className={s.heroTop}>
          <h1 className={s.logo}><span>EduForge</span></h1>
          <span className="badge" style={{background:'rgba(124,92,255,.14)',border:'1px solid rgba(124,92,255,.25)'}}>
            <span style={{width:6,height:6,borderRadius:'50%',background:'var(--brand)',boxShadow:'0 0 0 3px rgba(124,92,255,.18)'}}/>
            v0.1
          </span>
        </div>
        <p className={s.tagline}>PDF to Educational HTML Generator for Senior Engineers</p>
        <div className={s.chips}>
          <span className="chip">Pipeline: <b>GPT-4o</b></span>
          <span className="chip">OCR: <b>Marker + PyMuPDF</b></span>
          <span className="chip">Validation: <b>ISO/KOSHA</b></span>
        </div>
      </header>

      <div className={`glass ${s.card}`}>
        <h2 className={s.cardTitle}>PDF Upload</h2>

        <div
          className={`${s.drop} ${drag ? s.dropActive : ''}`}
          onClick={() => inputRef.current?.click()}
          onDragOver={e => { e.preventDefault(); setDrag(true) }}
          onDragLeave={() => setDrag(false)}
          onDrop={e => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files[0]) }}
        >
          <div className={s.dropIcon}>&#128196;</div>
          <div className={s.dropLabel}>PDF 파일을 드래그하거나 클릭하세요</div>
          <div className={s.dropHint}>산업/안전공학 관련 PDF 문서 (스캔본 지원)</div>
          <input ref={inputRef} type="file" accept=".pdf" hidden onChange={e => pick(e.target.files[0])} />
        </div>

        {file && (
          <div className={s.fileInfo}>
            <div className={s.fileIcon}>PDF</div>
            <span className={s.fileName}>{file.name}</span>
            <span className={s.fileSize}>{(file.size / 1024 / 1024).toFixed(1)} MB</span>
            <button className={s.fileRemove} onClick={() => { setFile(null); inputRef.current.value = '' }}>&times;</button>
          </div>
        )}

        {error && <div className={s.error}>{error}</div>}

        <button
          className={`btn btn-primary ${s.submitBtn}`}
          disabled={!file || uploading}
          onClick={submit}
        >
          {uploading ? '업로드 중...' : '교육용 HTML 생성'}
        </button>
      </div>

      {jobs.length > 0 && (
        <div className={`glass ${s.card}`}>
          <h2 className={s.cardTitle}>최근 작업</h2>
          <div className={s.jobList}>
            {jobs.map(([id, job]) => (
              <div key={id} className={s.jobItem}>
                <span className={s.jobId}>{id}</span>
                <span className={`${s.jobBadge} ${s[`jb_${job.status}`]}`}>{job.status}</span>
                {job.status === 'completed' && (
                  <div className={s.jobLinks}>
                    <a href={`/preview/${id}`} className="btn" style={{padding:'4px 10px',fontSize:11}}>보기</a>
                    <a href={`/api/download/${id}`} className="btn" style={{padding:'4px 10px',fontSize:11}}>다운로드</a>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <footer className={s.foot}>EduForge v0.1.0 — Powered by GPT-4o + Marker + LangGraph</footer>
    </div>
  )
}
