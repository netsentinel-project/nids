import { Compass, Plus } from '@phosphor-icons/react'
import { useNavigate } from 'react-router-dom'
import { EmptyState } from '../components/ui/EmptyState'
import { PrimaryButton } from '../components/ui/PrimaryButton'

export function NotFoundPage() {
  const navigate = useNavigate()

  return (
    <div className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8 sm:py-10 lg:px-12 lg:py-12">
      <div className="mx-auto max-w-2xl py-12">
        <EmptyState
          icon={<Compass size={40} weight="duotone" />}
          title="Page not found"
          description="The route you requested does not exist. Start a new network flow inspection or view saved runs."
          action={
            <PrimaryButton
              onClick={() => navigate('/')}
              icon={<Plus size={16} weight="regular" />}
            >
              Go to New analysis
            </PrimaryButton>
          }
        />
      </div>
    </div>
  )
}
