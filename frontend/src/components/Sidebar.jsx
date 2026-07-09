import { useState } from 'react'
import { renameConversation, deleteConversation } from '../api.js'
import { useAuth } from '../context/AuthContext.jsx'
import { logout } from '../api.js'

export default function Sidebar({ conversations, activeId, onSelect, onNew, onRename, onDelete }) {
  const { user, token, signOut } = useAuth()
  const [editingId, setEditingId] = useState(null)
  const [editTitle, setEditTitle] = useState('')
  const [menuId, setMenuId] = useState(null)

  async function handleLogout() {
    await logout(token)
    signOut()
  }

  async function submitRename(convId) {
    if (!editTitle.trim()) return
    await renameConversation(token, convId, editTitle)
    onRename(convId, editTitle)
    setEditingId(null)
  }

  async function handleDelete(convId) {
    await deleteConversation(token, convId)
    onDelete(convId)
    setMenuId(null)
  }

  function startEdit(conv) {
    setEditingId(conv.id)
    setEditTitle(conv.title)
    setMenuId(null)
  }

  // Group conversations by date
  const today = new Date().toDateString()
  const yesterday = new Date(Date.now() - 86400000).toDateString()
  const groups = { Today: [], Yesterday: [], 'Previous 7 days': [], Older: [] }

  conversations.forEach(c => {
    const d = new Date(c.updated_at).toDateString()
    if (d === today) groups['Today'].push(c)
    else if (d === yesterday) groups['Yesterday'].push(c)
    else if (Date.now() - new Date(c.updated_at) < 7 * 86400000) groups['Previous 7 days'].push(c)
    else groups['Older'].push(c)
  })

  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <span className="sidebar-logo">📚</span>
        <button className="new-chat-btn" onClick={onNew}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M12 5v14M5 12h14"/>
          </svg>
          New chat
        </button>
      </div>

      <nav className="sidebar-nav">
        {Object.entries(groups).map(([label, convs]) =>
          convs.length > 0 && (
            <div key={label} className="conv-group">
              <div className="conv-group-label">{label}</div>
              {convs.map(conv => (
                <div
                  key={conv.id}
                  className={`conv-item ${activeId === conv.id ? 'active' : ''}`}
                  onClick={() => { if (editingId !== conv.id) onSelect(conv.id) }}
                >
                  {editingId === conv.id ? (
                    <input
                      className="conv-rename-input"
                      value={editTitle}
                      onChange={e => setEditTitle(e.target.value)}
                      onBlur={() => submitRename(conv.id)}
                      onKeyDown={e => e.key === 'Enter' && submitRename(conv.id)}
                      autoFocus
                      onClick={e => e.stopPropagation()}
                    />
                  ) : (
                    <>
                      <span className="conv-title">{conv.title}</span>
                      <button
                        className="conv-menu-btn"
                        onClick={e => { e.stopPropagation(); setMenuId(menuId === conv.id ? null : conv.id) }}
                      >⋯</button>
                      {menuId === conv.id && (
                        <div className="conv-menu">
                          <button onClick={() => startEdit(conv)}>✏️ Rename</button>
                          <button onClick={() => handleDelete(conv.id)} className="danger">🗑️ Delete</button>
                        </div>
                      )}
                    </>
                  )}
                </div>
              ))}
            </div>
          )
        )}
        {conversations.length === 0 && (
          <div className="sidebar-empty">No conversations yet</div>
        )}
      </nav>

      <div className="sidebar-footer">
        <div className="user-info">
          <div className="user-avatar">{user?.email?.[0]?.toUpperCase()}</div>
          <span className="user-email">{user?.email}</span>
        </div>
        <button className="logout-btn" onClick={handleLogout} title="Sign out">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>
          </svg>
        </button>
      </div>
    </aside>
  )
}
