import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowLeft, ClipboardList, MessageSquare, Send, Store } from 'lucide-react'
import { Link, NavLink, useParams } from 'react-router'
import { FormError } from '../components/fields.jsx'
import LoadState from '../components/LoadState.jsx'
import { Button, Card, PageHeader } from '../components/ui.jsx'
import { formatDate, formatDateTime, formatTime, isToday } from '../lib/dates.js'
import { useForm } from '../lib/useForm.js'
import { validateMessage } from '../lib/validateMessage.js'
import { useStore } from '../store.jsx'

const POLL_MS = 4000

function ConversationLink({ conversation }) {
  const { id, project, last, unread } = conversation
  return (
    <NavLink
      to={`/messages/${id}`}
      className={({ isActive }) =>
        `block border-b border-line px-5 py-4 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-action ${
          isActive ? 'bg-action-soft' : 'hover:bg-gray-50'
        }`
      }
    >
      <span className="flex items-baseline justify-between gap-3">
        <span className={`truncate ${unread ? 'font-bold' : 'font-semibold'}`}>{conversation.with}</span>
        {last && (
          <span className="shrink-0 text-xs text-muted">
            {isToday(last.at) ? formatTime(last.at) : formatDate(last.at)}
          </span>
        )}
      </span>
      <span className="block truncate text-[13px] text-muted">{project}</span>
      <span className="mt-1 flex items-center justify-between gap-3">
        <span className={`truncate text-sm ${unread ? 'font-medium' : 'text-muted'}`}>
          {last?.mine && 'You: '}
          {last?.body}
        </span>
        {unread > 0 && (
          <span className="shrink-0 rounded-full bg-action px-2 py-0.5 text-xs font-semibold text-white">
            {unread}
            <span className="sr-only"> unread</span>
          </span>
        )}
      </span>
    </NavLink>
  )
}

function Composer({ onSend }) {
  const { values, setValue, field, handleSubmit, formError, saving } = useForm({
    initial: { body: '' },
    validate: ({ body }) => (body.trim() ? validateMessage({ body }) : {}),
    onSubmit: async ({ body }) => {
      if (!body.trim()) return
      await onSend(body)
      setValue('body', '')
    },
  })
  const { error, ...input } = field('body')

  return (
    <form onSubmit={handleSubmit} className="grid gap-3 border-t border-line p-4">
      <FormError message={formError || error} />
      <div className="flex items-end gap-3">
        <textarea
          {...input}
          aria-label="Message"
          rows={2}
          maxLength={2000}
          placeholder="Write a message"
          onKeyDown={(event) => {
            // Enter sends, Shift+Enter starts a new line.
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault()
              event.currentTarget.form.requestSubmit()
            }
          }}
          className="min-w-0 flex-1 resize-none rounded-lg border border-line px-4 py-2.5 text-[15px] outline-none placeholder:text-gray-400 focus:border-action focus:ring-2 focus:ring-action/30"
        />
        <Button type="submit" icon={Send} disabled={saving || !values.body.trim()}>
          Send
        </Button>
      </div>
    </form>
  )
}

function Thread({ conversation }) {
  const { request, account, refreshConversations } = useStore()
  const { id, unread } = conversation
  const [messages, setMessages] = useState(null)
  const [error, setError] = useState('')
  const listRef = useRef(null)

  const load = useCallback(async () => {
    try {
      setMessages(await request('GET', `/conversations/${id}/messages`))
      setError('')
    } catch (problem) {
      setError(problem.message)
    }
  }, [request, id])

  useEffect(() => {
    load()
    const timer = setInterval(() => document.hidden || load(), POLL_MS)
    return () => clearInterval(timer)
  }, [load])

  const lastMessage = messages?.at(-1)
  const lastId = lastMessage?.id

  // Follow new messages to the bottom.
  useEffect(() => {
    const list = listRef.current
    if (list) list.scrollTop = list.scrollHeight
  }, [lastId])

  // Messages count as read once they are on screen.
  const hasNew = unread > 0 || lastMessage?.mine === false
  useEffect(() => {
    if (!lastId || !hasNew) return
    request('POST', `/conversations/${id}/read`).then(refreshConversations, () => {})
  }, [id, lastId, hasNew, request, refreshConversations])

  const send = async (body) => {
    const message = await request('POST', `/conversations/${id}/messages`, { body })
    setMessages((prev) => [...(prev ?? []).filter((m) => m.id !== message.id), message])
    refreshConversations()
  }

  return (
    <>
      <div className="flex items-center gap-3 border-b border-line px-5 py-4">
        <Link to="/messages" aria-label="Back to conversations" className="rounded-lg p-2 hover:bg-gray-100 lg:hidden">
          <ArrowLeft size={20} aria-hidden="true" />
        </Link>
        <div className="min-w-0">
          <h2 className="truncate text-lg font-semibold">
            {account.role === 'seller' ? (
              conversation.with
            ) : (
              <Link to={`/sellers/${conversation.sellerId}`} className="hover:underline">
                {conversation.with}
              </Link>
            )}
          </h2>
          <p className="truncate text-sm text-muted">
            {conversation.projectId ? (
              <Link to={`/projects/${conversation.projectId}`} className="text-action hover:underline">
                {conversation.project}
              </Link>
            ) : (
              conversation.project
            )}{' '}
            · {conversation.topic}
          </p>
        </div>
      </div>
      <div ref={listRef} role="log" aria-label="Messages" tabIndex={0} className="min-h-0 flex-1 overflow-y-auto p-5">
        {!messages && <p className="text-center text-muted">{error ? '' : 'Loading…'}</p>}
        <ul className="grid gap-3">
          {messages?.map(({ id: messageId, body, at, mine }) => (
            <li key={messageId} className={`flex flex-col ${mine ? 'items-end' : 'items-start'}`}>
              <p
                className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-[15px] break-words whitespace-pre-wrap ${
                  mine ? 'bg-action text-white' : 'bg-gray-100'
                }`}
              >
                <span className="sr-only">{mine ? 'You' : conversation.with}: </span>
                {body}
              </p>
              <span className="mt-1 text-xs text-muted">{isToday(at) ? formatTime(at) : formatDateTime(at)}</span>
            </li>
          ))}
        </ul>
      </div>
      {error && (
        <div className="px-4 pb-3">
          <FormError message={error} />
        </div>
      )}
      <Composer onSend={send} />
    </>
  )
}

export default function MessagesPage() {
  const { id } = useParams()
  const { account, conversations, conversationsError, refreshConversations } = useStore()
  const isSeller = account.role === 'seller'

  const header = (
    <PageHeader
      title="Messages"
      subtitle={
        isSeller
          ? 'Talk to project managers about the materials they need.'
          : 'Talk to sellers about materials for your projects.'
      }
      actions={
        isSeller ? (
          <Button to="/requirements" icon={ClipboardList}>
            Open requirements
          </Button>
        ) : (
          <Button to="/marketplace" icon={Store}>
            Find sellers
          </Button>
        )
      }
    />
  )
  if (!conversations)
    return (
      <>
        {header}
        <LoadState error={conversationsError} retry={refreshConversations} />
      </>
    )

  const selected = conversations.find((c) => String(c.id) === id)
  return (
    <>
      {header}
      <Card className="grid h-[70dvh] min-h-[420px] grid-cols-1 overflow-hidden lg:grid-cols-[360px_minmax(0,1fr)]">
        <nav
          aria-label="Conversations"
          className={`min-h-0 overflow-y-auto border-line lg:block lg:border-r ${selected ? 'hidden' : ''}`}
        >
          {conversations.map((conversation) => (
            <ConversationLink key={conversation.id} conversation={conversation} />
          ))}
          {!conversations.length && (
            <p className="px-6 py-12 text-center text-muted">
              {isSeller
                ? 'No conversations yet. Start one from an open requirement.'
                : 'No conversations yet. Start one from a product or a seller in the marketplace.'}
            </p>
          )}
        </nav>
        <section className={`min-h-0 min-w-0 flex-col lg:flex ${selected ? 'flex' : 'hidden'}`}>
          {selected ? (
            <Thread key={selected.id} conversation={selected} />
          ) : (
            <div className="m-auto flex flex-col items-center gap-3 p-6 text-center text-muted">
              <MessageSquare size={40} aria-hidden="true" />
              {id ? 'This conversation was not found.' : 'Choose a conversation to read it.'}
            </div>
          )}
        </section>
      </Card>
    </>
  )
}
