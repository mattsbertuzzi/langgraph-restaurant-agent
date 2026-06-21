import { useState, useRef, useEffect } from 'react'

const SESSION_ID = crypto.randomUUID()
const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/chat'

const CHECKER = {
  backgroundColor: '#C41E1E',
  backgroundImage: 'repeating-conic-gradient(#C41E1E 0% 25%, #FFFFFF 0% 50%)',
  backgroundSize: '28px 28px',
}

const CHECKER_OVERLAY = {
  backgroundColor: 'rgba(160, 16, 16, 0.82)',
}

const FONT_DISPLAY = "'Alfa Slab One', serif"
const FONT_BODY = "'Inter', sans-serif"

const RED = '#C41E1E'
const DARK_RED = '#8B0000'
const CREAM = '#FFF5E6'
const DARK = '#1A0A00'
const GREEN = '#1B5E20'
const GOLD = '#FFD700'

const WELCOME = {
  id: 'welcome',
  role: 'luigi',
  text: "Buona sera. Luigi here. You want a table? Tell me your name, the date, what time, and how many people. I do the rest.",
}

export default function Chat() {
  const [messages, setMessages] = useState([WELCOME])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [booked, setBooked] = useState(false)
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  async function sendMessage() {
    const text = input.trim()
    if (!text || loading || booked) return

    setMessages(prev => [...prev, { id: crypto.randomUUID(), role: 'user', text }])
    setInput('')
    setLoading(true)

    try {
      const res = await fetch(API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text, session_id: SESSION_ID }),
      })
      if (!res.ok) throw new Error(`Server error ${res.status}`)
      const data = await res.json()
      setMessages(prev => [...prev, { id: crypto.randomUUID(), role: 'luigi', text: data.reply }])
      if (data.is_available) setBooked(true)
    } catch {
      setMessages(prev => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: 'luigi',
          text: "Something broke on my end. Not my fault. Try again in a moment.",
        },
      ])
    } finally {
      setLoading(false)
    }
  }

  function onKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100dvh', fontFamily: FONT_BODY, backgroundColor: CREAM }}>

      {/* ── HEADER ── */}
      <header style={CHECKER}>
        <div style={{ ...CHECKER_OVERLAY, padding: '18px 16px 14px', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '4px' }}>

          {/* Pizza row decorations */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', width: '100%', justifyContent: 'center' }}>
            <PizzaDecor />
            <h1 style={{
              fontFamily: FONT_DISPLAY,
              color: '#FFFFFF',
              fontSize: 'clamp(1.6rem, 5vw, 2.8rem)',
              textShadow: `3px 3px 0 ${DARK_RED}, -1px -1px 0 ${DARK_RED}`,
              letterSpacing: '0.04em',
              lineHeight: 1,
              userSelect: 'none',
            }}>
              LUIGI'S PIZZERIA
            </h1>
            <PizzaDecor />
          </div>

          <p style={{
            fontFamily: FONT_DISPLAY,
            color: GOLD,
            fontSize: '0.72rem',
            letterSpacing: '0.2em',
            userSelect: 'none',
          }}>
            ★&nbsp; NEW YORK'S FINEST SINCE 1947 &nbsp;★
          </p>

          {/* Green ribbon tagline */}
          <div style={{
            marginTop: '6px',
            backgroundColor: GREEN,
            borderRadius: '4px',
            padding: '3px 14px',
            border: `1px solid #4CAF50`,
          }}>
            <p style={{
              fontFamily: FONT_BODY,
              fontWeight: 600,
              color: '#FFFFFF',
              fontSize: '0.7rem',
              letterSpacing: '0.12em',
              textTransform: 'uppercase',
              userSelect: 'none',
            }}>
              🇮🇹 &nbsp;Book Your Table — Mangia! Mangia!&nbsp; 🇮🇹
            </p>
          </div>
        </div>
      </header>

      {/* ── MESSAGES ── */}
      <main style={{ flex: 1, overflowY: 'auto', padding: '20px 16px', display: 'flex', flexDirection: 'column', gap: '16px' }}>

        {messages.map(msg => (
          <MessageBubble key={msg.id} msg={msg} />
        ))}

        {loading && <TypingIndicator />}

        <div ref={bottomRef} />
      </main>

      {/* ── INPUT ── */}
      <div style={{ backgroundColor: '#FFFFFF', borderTop: `4px solid ${RED}`, padding: '14px 16px' }}>

        {/* Decorative stripe above input */}
        <div style={{ marginBottom: '10px', display: 'flex', alignItems: 'center', gap: '8px' }}>
          <div style={{ flex: 1, height: '2px', backgroundImage: `repeating-linear-gradient(90deg, ${RED} 0px, ${RED} 10px, transparent 10px, transparent 16px)` }} />
          <span style={{ fontSize: '18px', userSelect: 'none' }}>🍕</span>
          <div style={{ flex: 1, height: '2px', backgroundImage: `repeating-linear-gradient(90deg, ${RED} 0px, ${RED} 10px, transparent 10px, transparent 16px)` }} />
        </div>

        {booked ? (
          <div style={{
            maxWidth: '760px', margin: '0 auto', textAlign: 'center',
            padding: '12px 16px', borderRadius: '12px',
            backgroundColor: GREEN, color: '#FFFFFF',
            fontFamily: FONT_BODY, fontSize: '0.9rem', fontWeight: 600,
            letterSpacing: '0.04em',
          }}>
            Booking confirmed. See you soon.
          </div>
        ) : (
          <div style={{ display: 'flex', gap: '10px', maxWidth: '760px', margin: '0 auto' }}>
            <input
              type="text"
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder="Tell Luigi your reservation details..."
              disabled={loading}
              style={{
                flex: 1,
                border: `2px solid ${RED}`,
                borderRadius: '12px',
                padding: '12px 16px',
                backgroundColor: CREAM,
                color: DARK,
                fontSize: '0.95rem',
                fontFamily: FONT_BODY,
                outline: 'none',
                opacity: loading ? 0.7 : 1,
              }}
            />
            <button
              onClick={sendMessage}
              disabled={loading || !input.trim()}
              style={{
                backgroundColor: loading || !input.trim() ? '#E8A0A0' : RED,
                color: '#FFFFFF',
                border: `2px solid ${DARK_RED}`,
                borderRadius: '12px',
                padding: '12px 22px',
                fontFamily: FONT_DISPLAY,
                fontSize: '0.85rem',
                cursor: loading || !input.trim() ? 'not-allowed' : 'pointer',
                transition: 'background-color 0.15s',
                whiteSpace: 'nowrap',
                letterSpacing: '0.05em',
              }}
            >
              SEND IT!
            </button>
          </div>
        )}
      </div>

      {/* ── FOOTER ── */}
      <footer style={CHECKER}>
        <div style={{ ...CHECKER_OVERLAY, padding: '7px 16px', textAlign: 'center' }}>
          <p style={{
            fontFamily: FONT_DISPLAY,
            color: '#FFFFFF',
            fontSize: '0.65rem',
            letterSpacing: '0.15em',
            userSelect: 'none',
          }}>
            🍕 &nbsp;OPEN DAILY &nbsp;•&nbsp; RESERVATIONS: 555-PIZZA &nbsp;•&nbsp; EST. 1947&nbsp; 🍕
          </p>
        </div>
      </footer>

    </div>
  )
}

function MessageBubble({ msg }) {
  const isLuigi = msg.role === 'luigi'

  return (
    <div
      className="msg-enter"
      style={{
        display: 'flex',
        justifyContent: isLuigi ? 'flex-start' : 'flex-end',
        alignItems: 'flex-end',
        gap: '10px',
      }}
    >
      {isLuigi && <Avatar />}

      <div style={{
        maxWidth: 'min(72%, 560px)',
        padding: '12px 16px',
        borderRadius: isLuigi ? '18px 18px 18px 4px' : '18px 18px 4px 18px',
        backgroundColor: isLuigi ? RED : '#FFFFFF',
        color: isLuigi ? '#FFFFFF' : DARK,
        border: isLuigi ? `2px solid ${DARK_RED}` : `2px solid ${RED}`,
        fontSize: '0.92rem',
        lineHeight: '1.55',
        boxShadow: '2px 2px 10px rgba(0,0,0,0.09)',
        fontFamily: FONT_BODY,
      }}>
        {isLuigi && (
          <p style={{
            fontFamily: FONT_DISPLAY,
            fontSize: '0.62rem',
            color: GOLD,
            marginBottom: '4px',
            letterSpacing: '0.1em',
          }}>
            LUIGI
          </p>
        )}
        {msg.text}
      </div>

      {!isLuigi && (
        <div style={{
          width: '34px', height: '34px', borderRadius: '50%',
          backgroundColor: '#FFFFFF', border: `2px solid ${RED}`,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: '16px', flexShrink: 0,
        }}>
          👤
        </div>
      )}
    </div>
  )
}

function TypingIndicator() {
  return (
    <div className="msg-enter" style={{ display: 'flex', alignItems: 'flex-end', gap: '10px' }}>
      <Avatar />
      <div style={{
        padding: '14px 18px',
        borderRadius: '18px 18px 18px 4px',
        backgroundColor: RED,
        border: `2px solid ${DARK_RED}`,
        boxShadow: '2px 2px 10px rgba(0,0,0,0.09)',
        display: 'flex',
        gap: '5px',
        alignItems: 'center',
      }}>
        <span className="dot" />
        <span className="dot" />
        <span className="dot" />
      </div>
    </div>
  )
}

function Avatar() {
  return (
    <div style={{
      width: '40px',
      height: '40px',
      borderRadius: '50%',
      backgroundColor: RED,
      border: `2px solid ${DARK_RED}`,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      fontSize: '20px',
      flexShrink: 0,
      boxShadow: '1px 1px 6px rgba(0,0,0,0.2)',
    }}>
      👨🏻‍🍳
    </div>
  )
}

function PizzaDecor() {
  return (
    <div style={{ display: 'flex', gap: '4px', alignItems: 'center', opacity: 0.9 }}>
      <span style={{ fontSize: '20px', filter: 'drop-shadow(1px 1px 2px rgba(0,0,0,0.4))' }}>🍕</span>
      <span style={{ fontSize: '14px', filter: 'drop-shadow(1px 1px 2px rgba(0,0,0,0.4))' }}>🍅</span>
    </div>
  )
}
