import { useState, useEffect, useRef } from 'react'
import { renameConversation, deleteConversation, logout } from '../api.js'
import { useAuth } from '../context/AuthContext.jsx'

export default function Sidebar({ conversations, activeId, onSelect, onNew, onRename, onDelete }) {
  const { user, token, signOut } = useAuth()
  const [editingId, setEditingId] = useState(null)
  const [editTitle, setEditTitle] = useState('')
  const [menuId, setMenuId] = useState(null)
  const [showUserMenu, setShowUserMenu] = useState(false)
  const userMenuRef = useRef(null)

  // Close user menu when clicking outside
  useEffect(() => {
    function handleClickOutside(e) {
      if (userMenuRef.current && !userMenuRef.current.contains(e.target)) {
        setShowUserMenu(false)
      }
    }
    if (showUserMenu) {
      document.addEventListener('mousedown', handleClickOutside)
    }
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [showUserMenu])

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
      {/* App title */}
      <div className="sidebar-title">
        <span className="app-name">Tome</span>
      </div>

      {/* Divider */}
      <div className="sidebar-divider" />

      {/* New chat BELOW divider */}
      <div className="sidebar-new-chat-section">
        <button className="new-chat-btn" onClick={onNew}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M12 5v14M5 12h14"/>
          </svg>
          New chat
        </button>
      </div>

      {/* Conversation list */}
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

      {/* Footer — avatar only with click-outside-to-close */}
      <div className="sidebar-footer" ref={userMenuRef}>
        {showUserMenu && (
          <div className="user-menu">
            <div className="user-menu-email">{user?.email}</div>
            <button className="user-menu-logout" onClick={handleLogout}>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>
              </svg>
              Sign out
            </button>
          </div>
        )}
        <div className="user-section" onClick={() => setShowUserMenu(m => !m)}>
          <div className="user-avatar">{user?.email?.[0]?.toUpperCase()}</div>
        </div>
      </div>
    </aside>
  )
}