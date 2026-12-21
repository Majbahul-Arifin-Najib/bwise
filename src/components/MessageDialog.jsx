import { MessageSquare, Send } from 'lucide-react'
import { useNavigate } from 'react-router'
import { useForm } from '../lib/useForm.js'
import { validateMessage } from '../lib/validateMessage.js'
import { useStore } from '../store.jsx'
import Dialog, { DialogFooter } from './Dialog.jsx'
import { FormError, SelectInput, TextArea } from './fields.jsx'
import { Button } from './ui.jsx'

function MessageForm({ target, projects, onCancel }) {
  const { request, refreshConversations } = useStore()
  const navigate = useNavigate()
  const initial = { body: '' }
  if (projects) initial.projectId = projects.length === 1 ? projects[0].id : ''

  const { values, setValue, field, handleSubmit, formError, saving } = useForm({
    initial,
    validate: validateMessage,
    onSubmit: async (form) => {
      const { id } = await request('POST', '/conversations', { ...target, ...form })
      await refreshConversations()
      navigate(`/messages/${id}`)
    },
  })
  const label = (project) => `${project.name} (${project.id})`

  return (
    <form onSubmit={handleSubmit} noValidate>
      <div className="mt-5 grid gap-4 px-6 sm:px-7">
        {projects && (
          <SelectInput
            {...field('projectId')}
            value={projects.filter((p) => p.id === values.projectId).map(label)[0] ?? ''}
            onChange={(event) =>
              setValue('projectId', projects.find((p) => label(p) === event.target.value).id)
            }
            label="Which project is this for?"
            required
            placeholder="Select project"
            options={projects.map(label)}
          />
        )}
        <TextArea {...field('body')} label="Message" required placeholder="Write your message" maxLength={2000} />
        <FormError message={formError} />
      </div>
      <DialogFooter>
        <Button variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" icon={Send} disabled={saving}>
          Send Message
        </Button>
      </DialogFooter>
    </form>
  )
}

/**
 * Starts a conversation. `target` is { productId }, { sellerId } or { requirementId };
 * project managers also choose which of their open projects it is about.
 */
export default function MessageDialog({ target, name, about, onClose }) {
  const { account, projects } = useStore()
  const isManager = account.role === 'project_manager'
  const openProjects = projects.filter((project) => project.status !== 'Closed')
  const needsProject = isManager && !openProjects.length

  return (
    <Dialog
      open={Boolean(target)}
      onClose={onClose}
      icon={MessageSquare}
      title={`Message ${name}`}
      text={needsProject ? 'A conversation is linked to one of your projects, and you have no open project yet.' : about}
    >
      {needsProject ? (
        <DialogFooter>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button to="/projects/new">Create a project</Button>
        </DialogFooter>
      ) : (
        <MessageForm target={target} projects={isManager ? openProjects : null} onCancel={onClose} />
      )}
    </Dialog>
  )
}
