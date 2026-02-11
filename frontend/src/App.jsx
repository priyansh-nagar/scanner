import { useMemo, useState } from 'react'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const clauseLabels = {
  non_compete: 'Non-compete',
  arbitration: 'Arbitration',
  liability: 'Liability',
  termination: 'Termination',
  ip_ownership: 'IP ownership',
  data_privacy: 'Data privacy',
  auto_renewal: 'Auto renewal',
}

function getScoreClass(score) {
  if (score >= 75) return 'safe'
  if (score >= 45) return 'caution'
  return 'danger'
}

function getRiskBadgeClass(level = 'LOW') {
  const normalized = level.toUpperCase()
  if (normalized === 'HIGH') return 'risk-high'
  if (normalized === 'MEDIUM') return 'risk-medium'
  return 'risk-low'
}

export default function App() {
  const [file, setFile] = useState(null)
  const [text, setText] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [report, setReport] = useState(null)

  const scoreClass = useMemo(() => {
    if (!report?.safety_score && report?.safety_score !== 0) return 'caution'
    return getScoreClass(report.safety_score)
  }, [report])

  const onSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setReport(null)

    if (!file && !text.trim()) {
      setError('Please upload a file or paste contract text.')
      return
    }

    try {
      setLoading(true)
      const formData = new FormData()
      if (file) formData.append('file', file)
      if (text.trim()) formData.append('text', text.trim())

      const response = await axios.post(`${API_BASE_URL}/analyze`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })

      setReport(response.data.report)
    } catch (requestError) {
      const backendMessage = requestError?.response?.data?.detail
      setError(backendMessage || 'Could not analyze contract right now. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="container">
      <h1>AI Contract Risk Scanner</h1>
      <p className="subtitle">Upload a contract and get a plain-English risk report in seconds.</p>

      <section className="card">
        <form onSubmit={onSubmit}>
          <label htmlFor="fileInput">Upload contract (PDF or DOCX)</label>
          <input
            id="fileInput"
            type="file"
            accept=".pdf,.docx,.txt"
            onChange={(event) => setFile(event.target.files?.[0] || null)}
          />

          <label htmlFor="contractText">Or paste contract text</label>
          <textarea
            id="contractText"
            rows="8"
            placeholder="Paste legal agreement text here..."
            value={text}
            onChange={(event) => setText(event.target.value)}
          />

          <button type="submit" disabled={loading}>
            {loading ? 'Analyzing...' : 'Analyze Contract'}
          </button>
        </form>

        {error && <p className="error">{error}</p>}
      </section>

      {report && (
        <section className="results">
          <div className={`score-card ${scoreClass}`}>
            <p>Contract Safety Score</p>
            <h2>{report.safety_score ?? '-'}</h2>
            <span className={`risk-badge ${getRiskBadgeClass(report.risk_level)}`}>
              {report.risk_level || 'UNKNOWN'}
            </span>
          </div>

          <div className="card">
            <h3>5-Bullet Summary</h3>
            <ul>
              {(report.short_summary || []).slice(0, 5).map((item, index) => (
                <li key={`${item}-${index}`}>{item}</li>
              ))}
            </ul>
          </div>

          <div className="card">
            <h3>Plain English Explanation</h3>
            <p>{report.plain_english_explanation}</p>
          </div>

          <div className="card">
            <h3>Red Flags</h3>
            <div className="flags-grid">
              {(report.red_flags || []).map((flag, index) => (
                <article className="flag" key={`${flag}-${index}`}>
                  <p>{flag}</p>
                </article>
              ))}
            </div>
          </div>

          <div className="card">
            <h3>Clause-by-Clause Risk</h3>
            <div className="clause-list">
              {Object.entries(report.clauses || {}).map(([key, value]) => (
                <article className="clause" key={key}>
                  <header>
                    <h4>{clauseLabels[key] || key}</h4>
                    <span className={`risk-badge ${getRiskBadgeClass(value?.risk)}`}>
                      {value?.risk || 'LOW'}
                    </span>
                  </header>
                  <p><strong>Detected:</strong> {value?.present ? 'Yes' : 'No'}</p>
                  <p><strong>Why it matters:</strong> {value?.why_it_matters}</p>
                  <p><strong>Consequence:</strong> {value?.consequence_to_signer}</p>
                </article>
              ))}
            </div>
          </div>
        </section>
      )}
    </main>
  )
}
