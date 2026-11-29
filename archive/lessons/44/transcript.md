# 第 44 讲 · 模型上下文协议 MCP

课程 6 · Agent Harness 与工程落地。前一讲讨论如何定义和校验一次工具调用。本讲解释工作台如何发现多个服务提供的能力，交换数据与调用，逐次判断权限，并区分当前和历史协议的生命周期。

## 一、概念 · 谁管理上下文，谁提供能力

模型上下文协议（Model Context Protocol, MCP）为应用连接数据和可执行功能定义了统一的消息接口。以 3D 资产评审为例，工作台接入一个质量保证（Quality Assurance, QA）服务，借助同一客户端读取资产清单、执行三角面预算检查、获取评审模板。工具产生结构化证据，工作台决定哪些证据进入模型上下文、哪些动作需要用户同意。

| 术语 | 职责与例子 |
| --- | --- |
| Host（宿主） | 与用户交互并协调模型、策略、上下文和多个 MCP Client。例为 3D 资产工作台。 |
| Client（客户端） | Host 内部的协议端点，每个实例对应一个 Server，封装消息、核对响应、处理订阅。 |
| Server（服务端） | 提供专门能力，可为本地子进程或远程服务。例为 QA 证据服务。 |
| Resource（资源） | 通过统一资源标识符（Uniform Resource Identifier, URI）定位的数据，例如某版资产清单。通常由应用决定如何加入上下文。 |
| Tool（工具） | 由名称和输入模式描述的函数，例如计算预算是否超限。模型可以提议调用，宿主和服务端分别执行审批与访问校验。 |
| Prompt（提示模板） | 用户选取的模板，服务接受参数并返回带角色的消息。例为让模型总结现有证据并标记证据缺口。 |
| Transport（传输绑定） | 定义消息怎样编码、封装、送达和终止，如标准输入输出或 Streamable HTTP。 |

资源、工具、提示模板的控制主体是典型交互模式。应用可以设计自己的界面，读取清单也可能涉及敏感数据，获取模板本身只返回消息。MCP 使用 JSON-RPC，即基于 JSON 编码的远程过程调用（Remote Procedure Call, RPC）。和模型应用程序接口（Application Programming Interface, API）的工具调用一起使用时，宿主把 MCP 工具定义转成模型 API 能理解的声明，再将模型建议转成 MCP 请求。宿主也可以直接调用本地函数，或在不调用模型时使用 MCP。 [MCP 架构](https://modelcontextprotocol.io/specification/2026-07-28/architecture) · [资源](https://modelcontextprotocol.io/specification/2026-07-28/server/resources) · [工具](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) · [提示模板](https://modelcontextprotocol.io/specification/2026-07-28/server/prompts)

## 二、原理 · 版本、生命周期与传输

截至 2026 年 11 月 29 日，官方将 `2026-07-28` 标为当前版本。日期字符串标识协议修订，与软件开发工具包（Software Development Kit, SDK）版本和应用版本分别管理。 [官方版本状态](https://modelcontextprotocol.io/docs/2026-07-28/learn/versioning) · [2026-07-28 变更记录](https://modelcontextprotocol.io/specification/2026-07-28/changelog)

| 阶段 | 当前 `2026-07-28` | 握手版 `2025-11-25` |
| --- | --- | --- |
| 起始 | 无初始化握手。服务端必须实现 `server/discover`，客户端可先探查或直接发送业务请求。支持双时代的 stdio 客户端应先探查。 | 客户端先发 `initialize`，双方交换版本、身份信息和能力。成功后客户端发 `notifications/initialized`，进入正常操作。 |
| 操作 | 请求携带自己的协议版本和客户端能力。服务端独立接受或拒绝请求，若不支持所请求的版本，返回 `UnsupportedProtocolVersionError`，附支持版本集合。 | 采用初始化选定的版本与能力。Streamable HTTP 后续请求携带 `MCP-Protocol-Version`，服务端可以分配 `Mcp-Session-Id`。 |
| 跨调用状态 | 协议没有连接级会话。业务仍可维护资产记录或显式句柄，后者作为普通参数随请求传入，每次按主体检查权限。 | 协议依赖初始化建立的协商状态。HTTP 会话标识与业务授权分别校验。 |
| 结束 | 结束 HTTP 请求或订阅流，stdio 关闭子进程输入并处理退出。取消信号随绑定变化，例如 stdio 的 `notifications/cancelled`、HTTP 关闭响应流。 | 通过底层传输结束。结束已分配的 HTTP 会话时，客户端宜发送 `DELETE`，服务端可返回 `405`。 |

客户端收到支持版本集合后，在自己实现的版本中取交集，使用其对应生命周期和传输规范。兼容回退应按双方版本系列和绑定规则判断。现代 HTTP 的 `400` 也可能携带已识别的现代协议错误，单看状态码会误判。当前版中，服务端需要用户提供信息时，可通过多轮请求（Multi Round-Trip Requests, MRTR）的 `input_required` 结果请求输入，由 Client 携相应答复重发。握手版支持服务端向客户端发起独立的 JSON-RPC 请求。取消后仍要确认已有副作用的业务状态。 [当前版本与兼容性](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning) · [握手版生命周期](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) · [握手版传输](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) · [当前传输](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports)

- **stdio**。Client 启动子进程，服务端从 `stdin` 读取、向 `stdout` 写出一行一条 UTF-8 JSON-RPC 消息。日志走 `stderr`。子进程权限取决于进程身份、环境、文件与网络策略，调试时先查 `stdout` 是否混入普通日志。 [当前 stdio 规范](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio)
- **Streamable HTTP**。`2025-03-26` 引入该绑定，取代 `2024-11-05` 的 HTTP+SSE 绑定。当前版以单一 MCP 端点接收每条消息对应的 HTTP `POST`。请求可获单个 JSON 响应或与该请求关联的服务器发送事件（Server-Sent Events, SSE）流。当前版移除了独立 `GET` 流和协议会话，长时变更通知用 `subscriptions/listen` 的响应流。两代绑定都可出现媒体类型 `text/event-stream`，排障时应核对端点、方法和协议版。 [当前 Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http) · [早期 HTTP+SSE](https://modelcontextprotocol.io/specification/2024-11-05/basic/transports)

用四个布尔条件描述本课建议的最小权限门禁。

$$
\operatorname{allow}(s,a,o)=V(a,o)\land H(s,a,o)\land S(s,a,o)\land C(s,a,o).
$$

$s$ 是认证后的主体，$a$ 是动作，$o$ 是对象与版本，三者均为标识类别，无量纲。$V$ 表示输入满足版本和结构约束，$H$ 表示宿主策略允许，$S$ 表示服务端按可信身份、范围及对象策略判定允许，$C$ 表示用户同意可覆盖这次具体操作及共享范围。任何适用条件失败就停止。该式是工程模型，协议能力声明仅描述对方支持的功能。`tools/list` 出现 `check_triangle_budget` 也只说明当前可见，执行仍应逐次校验。 [规范中的同意与控制要求](https://modelcontextprotocol.io/specification/2026-07-28) · [工具安全要求](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)

## 三、数据结构 · 线上的请求与业务证据

在以下 `2026-07-28` 请求中，`id` 把响应同这一请求关联。业务重放和审计应另有操作或运行标识。

~~~json
{
  "jsonrpc": "2.0",
  "id": 5,
  "method": "tools/call",
  "params": {
    "name": "check_triangle_budget",
    "arguments": {"asset_id": "crate-v3"},
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientCapabilities": {},
      "io.modelcontextprotocol/clientInfo": {"name": "asset-workbench-lab", "version": "1.0.0"}
    }
  }
}
~~~

版本与客户端能力元数据是必需项，客户端身份信息为规范建议项，软件自报名称可用于展示和诊断。标准 JSON-RPC 请求有 `id`，通知无 `id` 且无 JSON-RPC 响应。响应以相同 `id` 关联请求，并包含 `result` 或 `error`。当前 MCP 的正常完成结果使用 `resultType: "complete"`。Streamable HTTP 在请求头还镜像版本 `MCP-Protocol-Version`、方法 `Mcp-Method`、必要时的名称或 URI `Mcp-Name`，绑定层按规范核对头与消息体。 [基础协议](https://modelcontextprotocol.io/specification/2026-07-28/basic) · [服务发现](https://modelcontextprotocol.io/specification/2026-07-28/server/discover) · [HTTP 请求头](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http#request-metadata)

| 操作 | 请求参数与响应字段 | 语义 |
| --- | --- | --- |
| `server/discover` | 通用 `_meta` → `supportedVersions`, `capabilities` | 观察特性和支持版本。 |
| `resources/list`, `resources/read` | 可分页列表，读取时用 `uri` → `contents[]` | 条目有 URI、名称，可声明 MIME 类型。读取结果可含 `text` 或 Base64 编码的 `blob`。 |
| `tools/list`, `tools/call` | 工具有 `name`, `inputSchema`，可有 `outputSchema`。按名称和 `arguments` 调用 → `content[]`, 可选 `structuredContent`, `isError` | 校验输入和结果，结构化证据可供机器门禁。`readOnlyHint` 等注解须结合可信来源和服务端真实约束解释。 |
| `prompts/list`, `prompts/get` | 模板元数据包含 `name` 与参数描述。按名称与参数获取 → `messages[]` | 每项有角色与内容。Host 依策略使用，文本属于外部内容。 |

这些消息没有固定的三维坐标系。夹具仅携带 `asset_id`、资产修订、规则修订和两个以三角面计数的非负整数，无顶点或空间变换。真实清单若含尺寸、包围盒或矩阵，需要连同单位、轴向、手性、源到目标变换和制品摘要一起定义。资产清单中的 `revision`、工具报告中的 `policy_revision` 和线上的协议版本分别追踪输入、验收逻辑和通信约定。 [资源数据结构](https://modelcontextprotocol.io/specification/2026-07-28/server/resources) · [工具数据结构](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) · [模板数据结构](https://modelcontextprotocol.io/specification/2026-07-28/server/prompts)

## 四、算法 · 从服务发现到受控分派

~~~mermaid
flowchart TD
  A["用户选择资产与评审动作"] --> B["Host 判定共享范围和同意"]
  B -->|允许| C["Client 选择版本与绑定"]
  C --> D["按需发现资源、工具与模板"]
  D --> E["构造请求并绑定资产版本"]
  E --> F{"Server 校验消息、权限和对象"}
  F -->|允许| G["读取清单、评估预算或生成模板"]
  G --> H["Host 校验返回并归档证据"]
  B -->|不允许| I["停止并记录原因"]
  F -->|不允许| I
~~~

1. Host 固定服务身份和允许的操作，决定这一任务可以共享的最小字段。Client 按绑定和版本选择兼容路径，按需发现描述。支持分页时遍历游标。若服务允许目录缓存，缓存键应体现服务、版本和授权范围，并遵守服务发布的缓存范围与期限。
2. 校验方法、工具名称、参数类型和对象标识。把最小必要资产引用装入请求并分配 `id`。宿主按风险与实际用户同意决定发起请求，项目批准可约束在特定资产版本和动作内。
3. 服务端检查传输和协议，依据可信主体、授权范围和对象权限检查访问，再运行预先注册的处理函数。目录过滤与直接调用要独立检查。同名工具可来自不同服务，Host 用服务标识与工具名共同路由。
4. Client 核对响应与 `id`，Host 限制结果大小、校验结构及来源后再使用。把协议错误、工具执行错误和业务验收结论分开记录。工具执行成功且 `within_budget=false` 是合格的检查证据，可据此阻止资产通过预算门禁。
5. 记录资产版本、规则版本、操作结果与相关请求，保护原始数据与凭据。发生超时先判断是否有未知副作用。对审批、覆盖、发布等继续查询操作状态，按持久操作标识恢复。

设 $b$ 为单个消息字节数，$n$ 为工具数，$k$ 为本次列举的条目数。用字典分派单条已知方法的平均查找代价约为 $O(1)$，解析和序列化约 $O(b)$。实际开销还受结构深度和字段校验约束。若目录已排序并分页，读取一页主要受该页 $k$ 与字节数影响。每次对全目录排序会增加 $O(n\log n)$。实验比较已缓存的两个整数，真实统计三角面或打开制品需另计读取和三角化开销。同进程固定工具集合可直接使用函数注册表，多宿主复用及独立部署时需要权衡协议层、版本与访问控制的成本。

## 五、工程实现 · 进程内复现消息

在仓库根目录，用 Python 3.10+ 和标准库运行。输入是脚本内的一个手工合成清单，资产 ID 为 `crate-v3`。

~~~bash
python examples/lesson44/mcp_lab.py --self-test --output examples/lesson44/example-report.json
~~~

预期终端打印 `10 fixture checks passed; repeat report matched`。保留报告包含每次 JSON 往返与核验项。`reviewer_trace` 记录发现、清单读取、工具执行及模板消息。`viewer_trace` 记录无需先发现即可读取、工具列表为空、直接命名仍被拒绝。三角面数 1200，示例预算 1000，检查成功但业务结果超限。该夹具用 `isError=true` 表示参数值不合规，用 JSON-RPC `error` 表示请求结构与版本错误。 [实验说明](../examples/lesson44/README.md) · [实际运行报告](../examples/lesson44/example-report.json)

该程序以序列化和反序列化模拟进程内传输，只覆盖 `2026-07-28` 请求子集。访问范围由测试驱动侧传给 Server，`4403` 是实验自定义的应用错误码。它没有 HTTP 状态码、网络、子进程、持久会话、流式通知、完整 JSON Schema 验证器、真实授权、DCC 或模型推理。目录过滤和业务范围在单一合成对象上运行，生产互操作性需用所选 SDK 与真实绑定另行测试。

部署时先缩小能力。将服务器进程固定为可信版本，并以专用身份启动，只注入所需环境和凭据，限定文件、网络、CPU 与时限。URI 通过明确的资源目录解析。需要授权的 HTTP 集成按规范校验令牌的接收方和范围，用已验证主体执行对象级权限。stdio 的保护落在本机进程边界与凭据管理。HTTP 服务须验证 `Origin`，本地绑定按规范建议仅监听回环接口。模型接收的模板、资源及工具文本保持外部内容标记，宿主按实际审批逐次决策。 [MCP 授权规范](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization) · [HTTP 端点安全](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)

| 故障现象 | 核对与恢复 |
| --- | --- |
| stdio 首条消息解析失败 | 检查启动路径、UTF-8、每行消息边界及 `stdout` 日志，同时查子进程退出码和 `stderr`。 |
| HTTP 返回 `400` 或 JSON-RPC 报 `-32022` | 对齐头部与消息元数据。解析 JSON-RPC 错误和 `supported`，按绑定规则选择版本或报告不兼容。 |
| 有目录描述却不能执行 | 检查当前凭据、授权范围、资源归属与审批对象版本，区分 HTTP 授权错误和应用拒绝。 |
| `isError=false` 但资产超限 | 检查指标口径及规则版本，将超限转入业务验收流程。 |

## 六、评价指标 · 互操作、权限和资产质量

| 指标 | 定义与方向 | 采样及真值 |
| --- | --- | --- |
| 互操作通过率 | $100N_{\mathrm{pass}}/N_{\mathrm{matrix}}\%$，越高越好。$N_{\mathrm{matrix}}$ 是事先定义的有效测试组合数，$N_{\mathrm{pass}}$ 是满足预期的组合数。 | 用经过复核的协议用例做真值。按 SDK 版本、协议修订、绑定、能力和正常/异常分层，计入超时。不同覆盖范围的比率不能直接比较。 |
| 错误放行率 | $100N_{\mathrm{allowed\ forbidden}}/N_{\mathrm{forbidden}}\%$，越低越好。分子是负例中服务实际放行的操作数，分母是纳入测试的按策略应拒绝操作数。 | 以复核过的主体 × 动作 × 对象权限矩阵为真值。目录不可见的直接调用也纳入测试。另报错误拒绝率，防止全拒绝掩盖可用性问题。 |
| 成功请求延迟 | 观察 Client 发起到收到并校验最终响应的用时，单位毫秒，报 p50、p95，越低越好。 | 同时记录调用种类、负载、消息大小、是否缓存、运行区域和超时率。流式首个事件耗时单列，和最终时间对应不同体验。 |

计数按用例或请求计，单位为次。比率分母为零时记未定义。p50 与 p95 是各组时延的第 50 和 95 百分位数。实验版本、所用输入和权限预期应随报告归档。教学夹具的十项检查衡量特定合成用例是否达到预期。跨 SDK 通过率、生产权限风险和网络延迟应基于相应的集成观测。

## 七、实际案例 · 预算超限的道具评审

以下是虚构的游戏道具验收。评审员针对交付候选 `crate-v3` 发起只读检查。Host 读取 `assetqa://manifest/crate-v3`，确认 `fixture-3` 及预算策略 `toy-budget-1`。用户同意后，准入的工具从清单读取 1,200 个三角面，规则允许 1,000 个。超额 200 个三角面，相对预算超出 20%，其计算为 $100(1200-1000)/1000$。资产因此没有通过该项业务门禁。用户另行选取评审模板，让模型总结证据和未知项。

同事的权限仅覆盖清单读取，服务端会拒绝他从其他入口发起检查。工具运行与发布是不同的授权动作。制作团队若输出减面后的候选，需要保存新版本与父版本关系，重新检查预算并复核轮廓、法线和材质。三角面预算为合成练习值，实际预算来自技术美术（Technical Art, TA）验收规范、目标平台、场景规模和性能数据。

## 八、面试追问

| 类型 | 问题 | 回答要点与下一问 |
| --- | --- | --- |
| 基础 | 如何把工作台、模型、Client 和 Server 画成一张图？ | 用户和模型经 Host 协作，Host 管理独立的 Client，Client 对其唯一 Server 收发消息。下一问可讨论多个服务有同名工具时怎样绑定服务标识。 |
| 原理 | 协议无状态后，资产检查的运行状态能存在哪里？ | 服务可跨调用维护业务记录，客户端携带显式引用，逐请求校验主体、对象权限与版本。下一问可谈如何用业务操作标识关联多次网络尝试。 |
| 排障 | 对方 HTTP 返回 `400`，可以直接走 `initialize` 吗？ | 先读响应体，区分现代版本错误、头部不匹配和真正的兼容回退条件。下一问可比较 stdio 的发现探查。 |
| 评测 | 工具目录按角色隐藏后如何验收权限？ | 对每个角色制作已授权、缺范围和对象无权用例，观察目录也直接测调用。分别报告错误放行与错误拒绝。下一问可讨论缓存如何避免跨用户复用目录。 |
| 反例 | `tools/call` 成功了，为什么资产还不能进入引擎？ | `isError=false` 表示工具执行成功，`within_budget=false` 表示业务超限。即便预算达标，目标引擎验收仍包含材料、LOD、碰撞等独立标准。下一问可谈证据与制品版本绑定。 |

## 九、小测

### 客观题

1. 哪一方负责组织用户同意和多个 MCP Client？ A. Host　B. 单个 Server　C. SSE 编码器
2. 希望应用按 URI 读取一版资产清单，用哪个方法？ A. `tools/call`　B. `resources/read`　C. `prompts/get`
3. `2026-07-28` 中谁必须支持 `server/discover`？ A. Client 必须首先调用　B. Server 必须实现，Client 可不先调用　C. 双方均可省略实现
4. 在 `2025-11-25` 中 `initialize` 成功后，客户端发什么？ A. `notifications/initialized`　B. `server/discover`　C. `tools/list` 作握手确认
5. 现代 Streamable HTTP 支持哪种响应？ A. 只能由早期 HTTP+SSE 的旧 GET 通道返回　B. POST 可得到 JSON 或该请求的 SSE 响应流　C. 必须为每次请求设置 `Mcp-Session-Id`
6. stdio 服务把调试日志写到哪里？ A. `stdout`　B. `stderr`　C. `stdin`
7. `tools/list` 中可见某工具，直接调用时应怎样？ A. 无条件放行　B. 只查名称是否匹配　C. 仍核对主体、动作和对象权限
8. `isError=false` 且 `within_budget=false` 说明什么？ A. JSON-RPC 失败　B. 工具成功且资产超预算　C. 检查已经批准资产交付
9. 自报 `clientInfo.name` 可以担当认证主体吗？ A. 可以　B. 由字符串长短决定　C. 不可以
10. 哪个是 `2026-07-28` 请求中的必需元数据？ A. 协议版本和客户端能力　B. OAuth 访问令牌正文和资产摘要　C. `Mcp-Session-Id`

| 题号 | 答案 | 理由 |
| --- | --- | --- |
| 1 | A | Host 持有宿主策略，管理 Client 和用户交互。 |
| 2 | B | 资源通过 URI 定位，`read` 取实际数据。 |
| 3 | B | 当前规范允许客户端直接请求，服务端须提供发现能力。 |
| 4 | A | 该无 ID 通知确认握手完成。 |
| 5 | B | SSE 可用作各 POST 的响应流，当前核心没有会话标识。 |
| 6 | B | `stdout` 承载协议消息。 |
| 7 | C | 目录可见性和执行授权各自需要策略。 |
| 8 | B | 协议、工具执行和业务评估有独立结果。 |
| 9 | C | 自报实现名称用于界面或诊断，认证依赖受信的边界。 |
| 10 | A | 它们位于请求 `params._meta` 中。 |

### 开放题与评分

1. 设计一个三角色资产 QA 服务，角色为查看者、评审者、发布者。给出资源、工具、模板和 Host 同意边界，以及两组拒绝用例。接口选择、角色与对象级权限、同意与对象动作绑定、未授权直调和对象越权预期各 1 分，共 4 分。
2. 画出一个支持两个版本系列的客户端在 stdio 与 HTTP 上选择协议的流程，并解释 `400`、`-32022` 与用户问题提示的关系。区分现代与握手建立方式、给出 stdio 探查、查看 HTTP 错误体和头部、说明无交集时的诊断各 1 分，共 4 分。
3. 用报告里合成结果设计资产验收证据，并说明换资产版本后旧证据还能用于什么。区分请求成功与工具执行及资产结果、绑定资产与规则版本、确定重验范围、说明旧证据可用于追溯与比较各 1 分，共 4 分。

客观题每题 1 分，满分 10。开放题满分 12。版本与传输错题重读第二节并手画两种时序，数据与错误归类错题重放第五节，权限错题在报告找出服务端拒绝直调的响应后重做第一题。课程 6 第 44 讲教学材料已准备，学习者练习与测验待验收。后续第 45 讲进入 Agent 架构。
