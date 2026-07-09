import { useState, useRef, useEffect } from 'react'
import { useAuth } from './context/AuthContext.jsx'
import AuthPage from './pages/AuthPage.jsx'
import Sidebar from './components/Sidebar.jsx'
import SourceCard from './components/SourceCard.jsx'
import {
  createConversation, listConversations,
  getMessages, streamQuestion,
} from './api.js'

function decodeHtml(text) {
  return text
    .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"').replace(/&#39;/g, "'")
}

export default function App() {
  const { token, loading } = useAuth()
  const [conversations, setConversations] = useState([])
  const [activeConvId, setActiveConvId] = useState(null)
  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const bottomRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => {
    if (token) loadConversations()
  }, [token])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function loadConversations() {
    const convs = await listConversations(token)
    setConversations(convs)
  }

  async function handleNewChat() {
    const conv = await createConversation(token)
    setConversations(prev => [{ id: conv.id, title: conv.title, updated_at: conv.created_at }, ...prev])
    setActiveConvId(conv.id)
    setMessages([])
    inputRef.current?.focus()
  }

  async function handleSelectConversation(convId) {
    setActiveConvId(convId)
    const data = await getMessages(token, convId)
    setMessages(data.messages.map(m => ({
      role: m.role,
      text: m.content,
      sources: m.sources || [],
    })))
  }

  async function handleAsk(e) {
    if (e) e.preventDefault()
    const q = question.trim()
    if (!q || isStreaming) return

    let convId = activeConvId
    if (!convId) {
      const conv = await createConversation(token)
      convId = conv.id
      setConversations(prev => [{ id: conv.id, title: conv.title, updated_at: conv.created_at }, ...prev])
      setActiveConvId(convId)
    }

    setQuestion('')
    setIsStreaming(true)
    setMessages(m => [...m, { role: 'user', text: q }, { role: 'assistant', text: '', sources: [], rewritten: null }])

    try {
      await streamQuestion(token, convId, q, (event) => {
        setMessages(m => {
          const copy = [...m]
          const last = { ...copy[copy.length - 1] }
          if (event.type === 'sources') {
            last.sources = event.sources || []
            last.rewritten = event.rewritten_query
          } else if (event.type === 'token') {
            last.text += event.token
          } else if (event.type === 'done') {
            // Update conversation title if auto-generated
            if (event.title) {
              setConversations(prev => prev.map(c =>
                c.id === convId ? { ...c, title: event.title, updated_at: new Date().toISOString() } : c
              ))
            }
          }
          copy[copy.length - 1] = last
          return copy
        })
      })
    } catch (err) {
      setMessages(m => {
        const copy = [...m]
        copy[copy.length - 1] = { role: 'assistant', text: `Error: ${err.message}`, sources: [] }
        return copy
      })
    } finally {
      setIsStreaming(false)
    }
  }

  if (loading) return <div className="loading-screen">Loading...</div>
  if (!token) return <AuthPage />

  return (
    <div className={`app-layout ${sidebarOpen ? 'sidebar-open' : ''}`}>
      {sidebarOpen && (
        <Sidebar
          conversations={conversations}
          activeId={activeConvId}
          onSelect={handleSelectConversation}
          onNew={handleNewChat}
          onRename={(id, title) => setConversations(prev => prev.map(c => c.id === id ? { ...c, title } : c))}
          onDelete={(id) => {
            setConversations(prev => prev.filter(c => c.id !== id))
            if (activeConvId === id) { setActiveConvId(null); setMessages([]) }
          }}
        />
      )}

      <div className="main-area">
        <header className="topbar">
          <button className="toggle-sidebar" onClick={() => setSidebarOpen(s => !s)}>
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M3 12h18M3 6h18M3 18h18"/>
            </svg>
          </button>
          <span className="topbar-title">
            {activeConvId
              ? conversations.find(c => c.id === activeConvId)?.title || 'Chat'
              : 'Research Paper Curator'}
          </span>
        </header>

        <main className="chat-area">
          {messages.length === 0 && (
            <div className="welcome">
              <h2>📚 Research Paper Curator</h2>
              <p>Ask questions about the latest arXiv papers in AI, ML, and NLP</p>
              <div className="suggestions">
                {[
                  'What are the latest advances in LLM agents?',
                  'Explain recent work on RAG systems',
                  'What are the LLM benchmarks used today?',
                  'How do verification frameworks for LLMs work?',
                ].map(s => (
                  <button key={s} className="suggestion-btn" onClick={() => setQuestion(s)}>
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg, i) => (
            <div key={i} className={`message-row ${msg.role}`}>
              <div className="message-avatar">
                {msg.role === 'user' ? '👤' : '📚'}
              </div>
              <div className="message-body">
                <div className="message-content">
                  {msg.role === 'assistant' ? decodeHtml(msg.text) : msg.text}
                  {msg.role === 'assistant' && !msg.text && isStreaming && <span className="cursor">▍</span>}
                </div>
                {msg.rewritten && (
                  <div className="rewritten-query">searched as: "{msg.rewritten}"</div>
                )}
                {msg.sources?.length > 0 && (
                  <div className="sources-section">
                    <div className="sources-label">Sources</div>
                    <div className="sources-grid">
                      {msg.sources.map((s, j) => (
                        <SourceCard key={j} index={j + 1} source={s} />
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))}
          <div ref={bottomRef} />
        </main>

        <div className="composer-area">
          <form className="composer" onSubmit={handleAsk}>
            <textarea
              ref={inputRef}
              value={question}
              onChange={e => setQuestion(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleAsk() } }}
              placeholder="Ask about recent research… (Enter to send, Shift+Enter for new line)"
              disabled={isStreaming}
              rows={1}
            />
            <button type="submit" disabled={isStreaming || !question.trim()} className="send-btn">
              {isStreaming
                ? <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>
                : <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M22 2L11 13M22 2L15 22l-4-9-9-4 20-7z"/></svg>
              }
            </button>
          </form>
          <div className="composer-hint">Research Paper Curator can make mistakes. Verify important information.</div>
        </div>
      </div>
    </div>
  )
}
