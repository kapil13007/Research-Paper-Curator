import { useState, useRef, useEffect } from 'react'
import { askStream } from './api.js'
import SourceCard from './components/SourceCard.jsx'

export default function App() {
  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState([]) // {role, text, sources?, rewritten?}
  const [loading, setLoading] = useState(false)
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function handleAsk(e) {
    if (e) e.preventDefault()
    const q = question.trim()
    if (!q || loading) return

    setQuestion('')
    setLoading(true)
    setMessages((m) => [...m, { role: 'user', text: q }])
    // placeholder assistant message that we stream into
    setMessages((m) => [...m, { role: 'assistant', text: '', sources: [], rewritten: null }])

    try {
      await askStream(q, (event) => {
        setMessages((m) => {
          const copy = [...m]
          const last = { ...copy[copy.length - 1] }
          if (event.type === 'sources') {
            last.sources = event.sources
            last.rewritten = event.rewritten_query
          } else if (event.type === 'token') {
            last.text += event.token
          }
          copy[copy.length - 1] = last
          return copy
        })
      })
    } catch (err) {
      setMessages((m) => {
        const copy = [...m]
        copy[copy.length - 1] = {
          role: 'assistant',
          text: `Something went wrong: ${err.message}. Is the backend running?`,
          sources: [],
        }
        return copy
      })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app">
      <header className="header">
        <h1>📚 Research Paper Curator</h1>
        <p>Ask questions about the latest arXiv papers — answers are grounded with citations.</p>
      </header>

      <main className="chat">
        {messages.length === 0 && (
          <div className="empty">
            <p>Try asking:</p>
            <button onClick={() => setQuestion('What are the latest advances in RAG systems?')}>
              What are the latest advances in RAG systems?
            </button>
            <button onClick={() => setQuestion('Summarize recent work on LLM agents')}>
              Summarize recent work on LLM agents
            </button>
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={`message ${msg.role}`}>
            <div className="bubble">
              {msg.text || (msg.role === 'assistant' && loading ? '▍' : '')}
            </div>
            {msg.rewritten && msg.rewritten !== '' && (
              <div className="rewritten">searched as: “{msg.rewritten}”</div>
            )}
            {msg.sources?.length > 0 && (
              <div className="sources">
                <h4>Sources</h4>
                <div className="source-grid">
                  {msg.sources.map((s, j) => (
                    <SourceCard key={j} index={j + 1} source={s} />
                  ))}
                </div>
              </div>
            )}
          </div>
        ))}
        <div ref={bottomRef} />
      </main>

      <form className="composer" onSubmit={handleAsk}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about recent research…"
          disabled={loading}
        />
        <button type="submit" disabled={loading || !question.trim()}>
          {loading ? '…' : 'Ask'}
        </button>
      </form>
    </div>
  )
}
