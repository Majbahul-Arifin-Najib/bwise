import { Lock } from 'lucide-react'
import { CLOSE_REASONS } from '../data/options.js'
import { useForm } from '../lib/useForm.js'
import Dialog, { DialogFooter } from './Dialog.jsx'
import { FormError, SelectInput, TextInput } from './fields.jsx'
import { Button } from './ui.jsx'

const validate = ({ reason }) => (reason ? {} : { reason: 'Select a reason.' })

function CloseProjectForm({ onCancel, onConfirm }) {
  const { field, handleSubmit, formError, saving } = useForm({
    initial: { reason: CLOSE_REASONS[0], note: '' },
    validate,
    onSubmit: onConfirm,
  })

  return (
    <form onSubmit={handleSubmit} noValidate>
      <div className="mt-5 grid gap-4 px-6 sm:px-7">
        <SelectInput {...field('reason')} label="Reason for closing" required options={CLOSE_REASONS} />
        <TextInput
          {...field('note')}
          label="Closing note"
          placeholder="Add a short note for your records"
          hint="Optional"
          maxLength={200}
        />
        <div className="rounded-lg border border-line bg-gray-50 p-4 text-sm text-muted">
          <p className="mb-2 font-semibold text-ink">After closing</p>
          <ul className="grid list-disc gap-1.5 pl-5">
            <li>Status changes to Closed and project details become read-only.</li>
            <li>Any open material requirements for this project are closed.</li>
            <li>The project stays in your list under the Closed tab.</li>
          </ul>
        </div>
        <FormError message={formError} />
      </div>
      <DialogFooter>
        <Button variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
        <Button variant="danger" type="submit" icon={Lock} disabled={saving}>
          Close Project
        </Button>
      </DialogFooter>
    </form>
  )
}

export default function CloseProjectDialog({ open, projectName, onClose, onConfirm }) {
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Close this project?"
      text={`Closing ${projectName} marks it as finished. You can still open it and see its history, but you won't be able to edit it anymore.`}
    >
      <CloseProjectForm onCancel={onClose} onConfirm={onConfirm} />
    </Dialog>
  )
}
