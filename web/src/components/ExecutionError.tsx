import { describeError } from '../api/client'
import { Notice } from './Notice'

export function ExecutionError({ error, title = '提交失败' }: { error: unknown; title?: string }) {
  const { code, message, requestId } = describeError(error)
  return (
    <div role="alert">
      <Notice tone="red" title={title + '（' + code + '）'}>
        {message}
        {requestId ? <div className="small muted">请求号 {requestId}</div> : null}
      </Notice>
    </div>
  )
}
