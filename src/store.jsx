import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { ACCOUNT_TYPES } from './data/options.js'
import { api } from './lib/api.js'
import { productFromForm, projectFromForm } from './lib/records.js'

const StoreContext = createContext(null)
const SIGNED_OUT = {
  status: 'ready',
  account: null,
  projects: [],
  products: [],
  conversations: null,
  conversationsError: '',
}
const POLL_MS = 10000

const describeAccount = (user) => ({
  ...user,
  typeLabel: ACCOUNT_TYPES[user.accountType].label,
  home: user.role === 'seller' ? '/products' : '/projects',
  initials: user.name
    .split(/\s+/)
    .slice(0, 2)
    .map((word) => word[0])
    .join('')
    .toUpperCase(),
})

/** Everything the app shows for this user, or the signed-out state for null. */
async function loadFor(user) {
  if (!user) return SIGNED_OUT
  const key = user.role === 'seller' ? 'products' : 'projects'
  return { ...SIGNED_OUT, account: describeAccount(user), [key]: await api('GET', `/${key}`) }
}

export function StoreProvider({ children }) {
  const [state, setState] = useState({ ...SIGNED_OUT, status: 'loading' })

  const start = async () => {
    try {
      setState(await loadFor(await api('GET', '/auth/me')))
    } catch (error) {
      setState({ ...SIGNED_OUT, status: 'error', message: error.message })
    }
  }

  useEffect(() => {
    start()
  }, [])

  const signIn = async (path, form) => setState(await loadFor(await api('POST', path, form)))

  // A request refused because the session ended sends the user back to the login page.
  const call = useCallback(async (...args) => {
    try {
      return await api(...args)
    } catch (error) {
      if (error.status === 401) setState(SIGNED_OUT)
      throw error
    }
  }, [])

  const email = state.account?.email
  const refreshConversations = useCallback(async () => {
    // Ignore an answer that arrives after someone else has signed in.
    const update = (change) =>
      setState((prev) => (prev.account?.email === email ? { ...prev, ...change } : prev))
    try {
      update({ conversations: await call('GET', '/conversations'), conversationsError: '' })
    } catch (error) {
      update({ conversationsError: error.message })
    }
  }, [call, email])

  // New messages are picked up on every page, so the header can show them.
  useEffect(() => {
    if (!email) return
    refreshConversations()
    const timer = setInterval(() => document.hidden || refreshConversations(), POLL_MS)
    return () => clearInterval(timer)
  }, [email, refreshConversations])

  const setList = (key, change) => setState((prev) => ({ ...prev, [key]: change(prev[key]) }))
  const add = (key, item) => setList(key, (list) => [item, ...list])
  const replace = (key, next) =>
    setList(key, (list) => list.map((item) => (item.id === next.id ? next : item)))

  const store = {
    ...state,
    request: call,
    refreshConversations,
    unread: (state.conversations ?? []).reduce((sum, c) => sum + c.unread, 0),
    retry: () => {
      setState({ ...SIGNED_OUT, status: 'loading' })
      start()
    },
    login: (form) => signIn('/auth/login', form),
    register: (form) => signIn('/auth/register', form),
    logout: async () => {
      await api('POST', '/auth/logout')
      setState(SIGNED_OUT)
    },

    addProject: async (form) => {
      const project = await call('POST', '/projects', projectFromForm(form))
      add('projects', project)
      return project
    },
    saveProject: async ({ id }, form) =>
      replace('projects', await call('PUT', `/projects/${id}`, projectFromForm(form))),
    closeProject: async ({ id }, details) =>
      replace('projects', await call('POST', `/projects/${id}/close`, details)),
    /** Shows a project the server changed as a side effect, such as a new history entry. */
    refreshProject: (project) => replace('projects', project),

    addProduct: async (form) => add('products', await call('POST', '/products', productFromForm(form))),
    saveProduct: async ({ id }, form) =>
      replace('products', await call('PUT', `/products/${id}`, productFromForm(form))),
    removeProduct: async (id) => {
      await call('DELETE', `/products/${id}`)
      setList('products', (list) => list.filter((product) => product.id !== id))
    },
  }

  return <StoreContext value={store}>{children}</StoreContext>
}

export const useStore = () => useContext(StoreContext)
