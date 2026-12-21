import { CircleCheck } from 'lucide-react'
import { DISTRICTS, EDITABLE_STATUSES, PROJECT_TYPES } from '../data/options.js'
import { useForm } from '../lib/useForm.js'
import { validateProject } from '../lib/validateProject.js'
import { DateInput, FormFooter, FormSection, MoneyInput, SelectInput, TextInput } from './fields.jsx'
import { Button, Card } from './ui.jsx'

export default function ProjectForm({ initial, onSubmit, cancelTo, submitLabel, footerNote, isNew }) {
  const { values, setValue, field, handleSubmit, formError, saving } = useForm({
    initial,
    validate: validateProject,
    onSubmit,
  })

  // A district belongs to one division, so changing division clears it.
  const changeDivision = (event) => {
    setValue('division', event.target.value)
    setValue('district', '')
  }

  return (
    <Card>
      <form onSubmit={handleSubmit} noValidate>
        <FormSection
          title="Basic information"
          text="Give your project a name and choose what kind of building it is."
        >
          <TextInput {...field('name')} label="Project name" required placeholder="e.g. Dhanmondi Residence" />
          <SelectInput
            {...field('type')}
            label="Project type"
            required
            placeholder="Select project type"
            options={PROJECT_TYPES}
            hint={isNew ? PROJECT_TYPES.join(', ') : undefined}
          />
        </FormSection>

        <FormSection
          title="Site location"
          text="Where the construction is taking place. Sellers near this location are shown to you."
        >
          <SelectInput
            {...field('division')}
            onChange={changeDivision}
            label="Division"
            required
            placeholder="Select division"
            options={Object.keys(DISTRICTS)}
          />
          <SelectInput
            {...field('district')}
            label="District"
            required
            placeholder="Select district"
            options={DISTRICTS[values.division] ?? []}
            hint={values.division ? undefined : 'Choose a division first.'}
          />
          <TextInput {...field('area')} label="Area / Thana" required placeholder="e.g. Dhanmondi" />
          <TextInput {...field('address')} label="Address" placeholder="House, road or block number" hint="Optional" />
        </FormSection>

        <FormSection
          title="Budget, dates & status"
          text="Your target spend, the dates you expect to work, and where the project stands now."
        >
          <MoneyInput
            {...field('budget')}
            setValue={(value) => setValue('budget', value)}
            label="Planned budget"
            required
            hint="Total amount you plan to spend, in Taka."
          />
          <SelectInput
            {...field('status')}
            label="Project status"
            required
            options={EDITABLE_STATUSES}
            hint={
              isNew
                ? 'New projects usually start as Planning.'
                : 'Changing status is recorded in the project history.'
            }
          />
          <DateInput
            {...field('startDate')}
            setValue={(value) => setValue('startDate', value)}
            label="Expected start date"
            required
          />
          <DateInput
            {...field('endDate')}
            setValue={(value) => setValue('endDate', value)}
            label="Expected end date"
            required
          />
        </FormSection>

        <FormFooter note={footerNote} error={formError}>
          <Button variant="secondary" to={cancelTo}>
            Cancel
          </Button>
          <Button type="submit" icon={CircleCheck} disabled={saving}>
            {submitLabel}
          </Button>
        </FormFooter>
      </form>
    </Card>
  )
}
