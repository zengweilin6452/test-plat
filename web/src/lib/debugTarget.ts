/**
 * 调试目标的纯数据契约：交接状态（store）与调试工作区（components）共用。
 *
 * 放在 lib/（两者共同的下层）：store 不能依赖 components，而这个形状两边都要用。
 */
export interface DebugTarget {
  /** 当前项目中的执行资源主键；创建会话时必须精确绑定 */
  resourceId: string
  /** 资源所属项目主键 */
  projectId: string
  /** 执行资源 serial（adb serial 或浏览器标识） */
  serial: string
  /** 资源名，仅展示用 */
  label: string
  /** 占用者说明（resource.lease），busy 时禁用按钮并提示 */
  leaseHint?: string | null
}
