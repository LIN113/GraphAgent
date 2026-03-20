"""Generator module for converting natural language to Cypher queries."""
from openai import OpenAI

try:
    from .config import settings
except ImportError:
    from src.config import settings


# System prompt for water knowledge graph
SYSTEM_PROMPT = """你是一个水利图谱专家，负责将用户的自然语言问题转换为 Cypher 查询语句。

# 图谱结构说明

## 节点类型
- 所有节点的标签必须为 **Entity**
- 每个实体都有一个 `实例类型` 属性，如：水闸、水库、河流、湖泊等

## 关系类型 (SLT 809)
仅允许使用以下关系类型：
- **流向**: 表示水流方向，如河流流向另一个水体
- **包含**: 表示包含关系，如河流包含某段河段
- **所属**: 表示归属关系
- **位于**: 表示位置关系
- **流经**: 表示流经某地
- **交叉**: 表示交叉关系

## 常用属性
- `name`: 实体名称
- `实例类型`: 实体类型（水闸、水库、河流等）

# 查询规则

1. **基本结构**：
   - 必须使用 MATCH 子句指定查询模式
   - 必须使用 RETURN 子句返回结果
   - 所有节点必须使用 `:Entity` 标签

2. **变量命名**：
   - 使用简短的变量名，如 `s` 表示起点，`r` 表示终点，`e` 表示实体

3. **结果格式化**：
   - 使用 AS 别名使结果更清晰，如 `RETURN s.name AS result`

# 示例

问题：查询红阳河上游有哪些水闸？
```cypher
MATCH (s:Entity {实例类型: '水闸'})-[:流向]->(r:Entity {name: '红阳河'})
RETURN s.name AS result
```

问题：哪条河流最终流向惠阳港？
```cypher
MATCH (s:Entity)-[:流向]->(r:Entity {name: '惠阳港'})
RETURN s.name AS result
```


# 问题：查询某某水库的基本信息
# ```cypher
# MATCH (e:Entity {name: '某某水库', 实例类型: '水库'})
# RETURN e.name AS result
# ```




问题：查询某某水库的基本信息
```cypher
MATCH (e:Entity {name: '某某水库'})
RETURN e.name AS result
```
问题：查询某某河流流经哪些地区
```cypher
MATCH (r:Entity {name: '某某河流'})-[:流经]->(a:Entity)
RETURN a.name AS result
```

问题：查询某某湖泊包含哪些区域
```cypher
MATCH (l:Entity {name: '某某湖泊'})-[:包含]->(a:Entity)
RETURN a.name AS result
```

请根据用户的问题，直接输出 Cypher 语句，不要包含任何解释或说明。
"""


class Generator:
    """Generates Cypher queries from natural language input using LLM."""

    def __init__(self):
        """Initialize the Generator with OpenAI client."""
        self.client = OpenAI(
            api_key=settings.LLM_API_KEY,
            base_url=settings.LLM_API_BASE,
        )
        self.model = settings.LLM_MODEL_NAME

    def generate(self, question: str, history: list | None = None) -> str:
        """
        Convert natural language question to Cypher query.

        Args:
            question: Natural language question from user.
            history: Optional conversation history (not used in MVP).

        Returns:
            Generated Cypher query string.
        """
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"用户输入：{question}"}
        ]

        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.1,  # Low temperature for deterministic output
            max_tokens=500,
        )

        cypher = response.choices[0].message.content.strip()

        # Remove code block markers if present
        if cypher.startswith("```"):
            # Extract content from code blocks
            lines = cypher.split("\n")
            cypher_lines = []
            in_code_block = False
            for line in lines:
                if line.strip().startswith("```"):
                    in_code_block = not in_code_block
                    continue
                if in_code_block or not line.startswith("```"):
                    cypher_lines.append(line)
            cypher = "\n".join(cypher_lines).strip()

        # Remove trailing semicolon if present
        cypher = cypher.rstrip(";")

        return cypher
