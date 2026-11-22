import { useRef } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useLocation, useNavigate } from 'react-router-dom'
import { createRun } from '../api/endpoints'
import { runLocation } from '../lib/navigation'
import type { RunRecord } from '../types'
import { Button } from './Button'
import { ExecutionError } from './ExecutionError'
import { newRequestKey } from './wizard/wizardModel'

export function RerunButton({ run, revisionId, onClose }: {
  run: RunRecord
  revisionId: string
  onClose: () => void
}) {
  const client = useQueryClient()
  const navigate = useNavigate()
  const { search } = useLocation()
  const key = useRef<string | null>(null)
  const rerun = useMutation({
    mutationFn: () => createRun({
      application_id: run.application.id,
      task_id: run.task_id!,
      revision_id: revisionId,
      platform: run.platform,
      request_key: key.current ??= newRequestKey(),
      parent_run_id: run.id,
    }),
    onSuccess: created => {
      for (const query of ['runs', 'tasks', 'overview']) void client.invalidateQueries({ queryKey: [query] })
      onClose()
      navigate(runLocation(search, created.id))
    },
  })

  if (!run.task_id) return null
  return <>
    <Button disabled={rerun.isPending} onClick={() => rerun.mutate()}>
      {rerun.isPending ? '正在提交重跑…' : '按原输入重跑'}
    </Button>
    {rerun.isError ? <ExecutionError error={rerun.error} title="重跑失败" /> : null}
  </>
}
