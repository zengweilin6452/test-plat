# ADR 0002：pytest 代码副本使用进程隔离目录

- **状态：** Accepted
- **日期：** 2026-11-28
- **范围：** server/tests

## 背景

测试套件已为 PostgreSQL 使用独立临时数据目录，但固定代码副本 helper server/tests/_p3_common.py::_make_code_copy() 通过 configured_code_copies_root() 写入默认的 data/code-copies。

这会让测试运行在数据库之外产生持久文件副作用。原工作区只读统计发现约 8,697 个代码副本目录，其中约 8,693 个以 p3test- 开头。不能仅凭目录名断定全部可删除。

## 决策

- pytest 进程启动时覆盖 TESTDOCK_CODE_COPIES_DIR，指向唯一的 .runtime/test-code-copies-<uuid>。
- 测试结束时只清理该进程创建的临时根目录。
- pytest 进程结束时恢复调用前的环境变量。
- 测试 helper 继续使用生产代码的 configured_code_copies_root()，不另造测试专用复制实现。
- 不自动清理历史 data/code-copies 内容。

## 后果

**正面：**

- 测试代码副本与开发数据隔离。
- 测试 helper 和生产路径解析共用同一实现。
- 测试结束不会留下本次正常运行生成的固定副本。

**限制：**

- 进程被强制终止时，临时目录可能残留在 .runtime；这不会污染共享 data/。
- 历史目录仍占用磁盘空间，需要独立的数据审计和用户确认，不能由本 ADR 授权删除。

## 验证

- test_test_data_isolation.py
- test_03_code_copy.py
- Ruff 与 diff check
