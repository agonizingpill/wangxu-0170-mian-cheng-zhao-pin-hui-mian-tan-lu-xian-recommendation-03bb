# 面程 · 招聘会面谈路线推荐接口字段

`POST /login` 接收 role 和 password，取返回的 token 写入 `Authorization: Bearer <token>`。默认会话一小时。`GET /catalog` 列出请求字段。输入不接受多余字段。`list` 是非空字符串的数组，可为空数组。`dict` 是 JSON 对象。时间值由上游提供，示例按同一业务时间基准重放。

`POST /actions/<命令>` 支持可选的 `Idempotency-Key` 与十进制版本头 `If-Match`。同一角色的请求号不可更换内容，重试返回首次提交的回执。读取最新值请查 `GET /records/<表名>?id=<主键>`。省略 id 返回分页结果，支持 limit、after 偏移和 URL 编码的 where 等值过滤 JSON。`GET /history/<表名>?id=<主键>&after=0` 返回版本序列。`GET /changes?after=0` 返回字段差异，后续传入 cursor。viewer 可查当前记录、历史和变更。

### 求职意向

`POST /actions/register`

请求字段为 person (str)，skills (list)，tracks (list)，pace (int)。首字段 `person` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `profile_incomplete`、`duplicate_track`、`duplicate_skill`。

```json
{
  "person": "J",
  "skills": [
    "SQL",
    "Python"
  ],
  "tracks": [
    "数据",
    "开发"
  ],
  "pace": 50
}
```

### 面谈展位

`POST /actions/exhibit`

请求字段为 stall (str)，track (str)，abilities (list)，xpos (int)，ypos (int)，duration (int)，closes (int)。首字段 `stall` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `invalid_stall`、`bad_abilities`、`stall_moved`、`track_changed`。

```json
{
  "stall": "A",
  "track": "数据",
  "abilities": [
    "SQL"
  ],
  "xpos": 50,
  "ypos": 0,
  "duration": 5,
  "closes": 90
}
```

### 现场排队

`POST /actions/queueup`

请求字段为 stall (str)，waiting (int)，vacancies (int)，stamp (int)。首字段 `stall` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注delay。

常见拒绝代码包括 `not_open`、`bad_count`、`stale_count`。

```json
{
  "stall": "A",
  "waiting": 0,
  "vacancies": 1,
  "stamp": 1
}
```

### 限时路线

`POST /actions/itinerary`

请求字段为 walk (str)，person (str)，start_min (int)，finish_min (int)。首字段 `walk` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注stops、payoff、revisions。

常见拒绝代码包括 `time_window`、`route_frozen`、`narrow_tracks`。

```json
{
  "walk": "W",
  "person": "J",
  "start_min": 2,
  "finish_min": 14
}
```

### 面谈签到

`POST /actions/checkin`

请求字段为 slip (str)，walk (str)，stall (str)，minute (int)。首字段 `slip` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注person、depart。

常见拒绝代码包括 `not_planned`、`queue_expired`、`repeat_interview`、`stop_order`、`missed_slot`。

```json
{
  "slip": "X",
  "walk": "W",
  "stall": "A",
  "minute": 3
}
```

## 关联写入

`GET /effects/<表名>?id=<主键>&rev=<版本>` 查询同一命令写入的全部行。`before` 为 0 时代表新记录，`superseded` 表示查询时该版本已被后续业务覆盖。
