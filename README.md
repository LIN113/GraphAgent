# NL2Cypher Agent

将自然语言转换为 Cypher 查询语句的水利知识图谱 Agent (MVP 版本)。

## 项目结构

```
GraphAgent/
├── .env.example          # 环境变量模板
├── requirements.txt      # Python 依赖
├── README.md            # 项目说明
└── src/
    ├── __init__.py      # 包初始化
    ├── config.py        # 配置模块
    ├── generator.py     # NL2Cypher 生成器
    ├── guardrails.py    # Cypher 验证器
    ├── executor.py      # Neo4j 执行器
    └── main.py          # FastAPI 主程序
```

## 环境变量配置

复制 `.env.example` 为 `.env` 并配置以下变量：

```bash
# LLM API 配置
LLM_API_BASE=https://api.openai.com/v1
LLM_API_KEY=sk-xxxx....
LLM_MODEL_NAME=gpt-oss:20b

# Neo4j 数据库配置
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password
```

## 安装依赖

```bash
pip install -r requirements.txt
```

## 启动服务

```bash
uvicorn src.main:app --reload
```

服务将在 `http://localhost:8000` 启动。

## API 接口

### 自然语言问答接口

**Endpoint:** `POST /api/v1/water/query`

**Request:**
```json
{
  "question": "查询红阳河上游有哪些水闸？",
  "history": []
}
```

**Response (成功):**
```json
{
  "status": "success",
  "data": {
    "cypher": "MATCH (s:Entity {实例类型: '水闸'})-[:流向]->(r:Entity {name: '红阳河'}) RETURN s.name AS result",
    "raw_results": [
      {"result": "红阳河1号闸"},
      {"result": "东郊拦河闸"}
    ],
    "answer": "根据图谱查询，共找到 2 个结果，分别是：红阳河1号闸、东郊拦河闸。"
  }
}
```

**Response (拦截器拦截):**
```json
{
  "status": "fail",
  "error": {
    "code": 403,
    "type": "GUARDRAIL_VIOLATION",
    "message": "检测到非法的数据库操作指令，仅允许查询操作。"
  }
}
```

## CURL 测试示例

**Linux/macOS:**

```bash
curl -X POST "http://localhost:8000/api/v1/water/query" \
  -H "Content-Type: application/json" \
  -d '{"question": "查询红阳河上游有哪些水闸？"}'
```

**Windows PowerShell:**

```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/v1/water/query" `
  -ContentType "application/json" `
  -Body '{"question": "查询红阳河上游有哪些水闸？"}'
```

**Windows CMD:**

```cmd
curl -X POST "http://localhost:8000/api/v1/water/query" -H "Content-Type: application/json" -d "{\"question\": \"查询红阳河上游有哪些水闸？\"}"
```

## 模块说明

### Generator (生成器)
- 接收自然语言输入
- 调用 LLM 生成 Cypher 语句
- 返回原始 Cypher 字符串

### Guardrails (拦截器)
在执行前进行"硬过滤"：
- **只读校验**: 拦截 CREATE、DELETE、SET、MERGE 等写操作
- **结构校验**: 必须包含 MATCH 和 RETURN
- **标签校验**: Label 必须为 Entity
- **关系校验**: 关系类型必须在允许范围内

### Executor (执行器)
- 通过 Neo4j Driver 连接数据库
- 执行 Cypher 查询
- 超时控制 (默认 5 秒)
- 自动重试机制
- 异常处理

## API 文档

启动服务后访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
