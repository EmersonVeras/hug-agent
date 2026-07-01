import { useEffect, useRef, useState } from 'react'
import '../styles/chat.css'

const API_URL = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000'

const starterMessages = [
  {
    id: 'welcome',
    role: 'assistant',
    content:
      'Olá. Sou seu assistente de apoio. Você pode conversar em português e eu vou manter o contexto da conversa ao longo da sessão.',
  },
]

function ChatPage() {
  const [patientId, setPatientId] = useState('')
  const [draft, setDraft] = useState('')
  const [conversationId, setConversationId] = useState('')
  const [messages, setMessages] = useState(starterMessages)
  const [isSending, setIsSending] = useState(false)
  const [error, setError] = useState('')
  const messagesEndRef = useRef(null)

  useEffect(() => {
    const storedPatientId = window.localStorage.getItem('hug-agent-patient-id')
    const storedConversationId = window.localStorage.getItem('hug-agent-conversation-id')

    if (storedPatientId) {
      setPatientId(storedPatientId)
    } else {
      const generatedPatientId = crypto.randomUUID()
      window.localStorage.setItem('hug-agent-patient-id', generatedPatientId)
      setPatientId(generatedPatientId)
    }

    if (storedConversationId) {
      setConversationId(storedConversationId)
    }
  }, [])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleResetConversation = () => {
    window.localStorage.removeItem('hug-agent-conversation-id')
    setConversationId('')
    setMessages(starterMessages)
    setError('')
  }

  const handleSubmit = async (event) => {
    event.preventDefault()

    const trimmedMessage = draft.trim()
    if (!trimmedMessage || !patientId || isSending) {
      return
    }

    const userMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: trimmedMessage,
    }

    setMessages((currentMessages) => [...currentMessages, userMessage])
    setDraft('')
    setIsSending(true)
    setError('')

    try {
      const response = await fetch(`${API_URL}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          patient_id: patientId,
          conversation_id: conversationId || undefined,
          message: trimmedMessage,
        }),
      })

      if (!response.ok) {
        throw new Error('Não foi possível enviar a mensagem.')
      }

      const data = await response.json()

      if (data.conversation_id) {
        setConversationId(data.conversation_id)
        window.localStorage.setItem('hug-agent-conversation-id', data.conversation_id)
      }

      setMessages((currentMessages) => [
        ...currentMessages,
        {
          id: `assistant-${Date.now()}`,
          role: 'assistant',
          content: data.message,
        },
      ])
    } catch (requestError) {
      setError(requestError.message)
      setMessages((currentMessages) => currentMessages.slice(0, -1))
    } finally {
      setIsSending(false)
    }
  }

  return (
    <main className="chat-shell">
      <section className="chat-layout">
        <aside className="chat-sidebar">
          <p className="chat-eyebrow">Hug Agent</p>
          <h1>Chat de apoio com memória de contexto</h1>
          <p className="sidebar-copy">
            O frontend envia cada nova mensagem para o agente e mantém o mesmo
            <strong> patient_id </strong>
            e
            <strong> conversation_id </strong>
            no navegador para preservar a conversa.
          </p>

          <dl className="session-card">
            <div>
              <dt>Paciente</dt>
              <dd>{patientId || 'Gerando identificador...'}</dd>
            </div>
            <div>
              <dt>Conversa</dt>
              <dd>{conversationId || 'Nova conversa automática'}</dd>
            </div>
          </dl>

          <button type="button" className="chat-secondary-button" onClick={handleResetConversation}>
            Iniciar nova conversa
          </button>
        </aside>

        <section className="chat-panel">
          <header className="chat-header">
            <div>
              <p className="chat-eyebrow">Conversa atual</p>
              <h2>Assistente em português</h2>
            </div>
            <span className={`chat-status-pill ${isSending ? 'is-busy' : 'is-ready'}`}>
              {isSending ? 'Respondendo...' : 'Pronto'}
            </span>
          </header>

          <div className="message-list">
            {messages.map((message) => (
              <article key={message.id} className={`message-bubble ${message.role}`}>
                <span className="message-role">
                  {message.role === 'assistant' ? 'Assistente' : 'Você'}
                </span>
                <p>{message.content}</p>
              </article>
            ))}

            {error ? <p className="error-banner">{error}</p> : null}
            <div ref={messagesEndRef} />
          </div>

          <form className="composer" onSubmit={handleSubmit}>
            <label className="composer-label" htmlFor="message">
              Sua mensagem
            </label>
            <textarea
              id="message"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="Descreva como você está se sentindo..."
              rows="4"
              disabled={isSending}
            />
            <div className="composer-footer">
              <p>
                API:
                <span>{API_URL}</span>
              </p>
              <button type="submit" className="chat-primary-button" disabled={isSending || !draft.trim()}>
                Enviar
              </button>
            </div>
          </form>
        </section>
      </section>
    </main>
  )
}

export default ChatPage
