"""Guardrails module for Cypher query validation."""
import re
from enum import Enum
from typing import Optional


class GuardrailViolationType(str, Enum):
    """Types of guardrail violations."""
    WRITE_OPERATION = "WRITE_OPERATION"
    MISSING_REQUIRED_CLAUSE = "MISSING_REQUIRED_CLAUSE"
    INVALID_LABEL = "INVALID_LABEL"
    INVALID_RELATIONSHIP = "INVALID_RELATIONSHIP"


class GuardrailViolation(Exception):
    """Exception raised when a Cypher query fails guardrail validation."""

    def __init__(self, violation_type: GuardrailViolationType, message: str):
        self.violation_type = violation_type
        self.message = message
        super().__init__(message)


class Guardrails:
    """Validator for Cypher queries to ensure safety and compliance."""

    # Write operation keywords that are not allowed
    WRITE_KEYWORDS = [
        "CREATE", "DELETE", "SET", "MERGE", "DROP",
        "REMOVE", "DETACH", "LOAD", "CALL"
    ]

    # Allowed node labels
    ALLOWED_LABELS = {"Entity"}

    # Allowed relationship types (SLT 809)
    ALLOWED_RELATIONSHIPS = {
        "流向", "包含", "所属", "位于", "流经", "交叉"
    }

    @classmethod
    def validate(cls, cypher: str) -> None:
        """
        Validate a Cypher query against guardrail rules.

        Args:
            cypher: The Cypher query string to validate.

        Raises:
            GuardrailViolation: If the query fails any validation check.
        """
        cls._check_write_operations(cypher)
        cls._check_required_clauses(cypher)
        cls._check_labels(cypher)
        cls._check_relationships(cypher)

    @classmethod
    def _check_write_operations(cls, cypher: str) -> None:
        """Check if the query contains any write operations."""
        cypher_upper = cypher.upper()
        for keyword in cls.WRITE_KEYWORDS:
            # Use word boundary to avoid partial matches
            pattern = r"\b" + keyword + r"\b"
            if re.search(pattern, cypher_upper):
                raise GuardrailViolation(
                    GuardrailViolationType.WRITE_OPERATION,
                    f"检测到非法的数据库操作指令，仅允许查询操作。"
                )

    @classmethod
    def _check_required_clauses(cls, cypher: str) -> None:
        """Check if the query contains MATCH and RETURN clauses."""
        cypher_upper = cypher.upper()

        if not re.search(r"\bMATCH\b", cypher_upper):
            raise GuardrailViolation(
                GuardrailViolationType.MISSING_REQUIRED_CLAUSE,
                "Cypher 查询必须包含 MATCH 子句。"
            )

        if not re.search(r"\bRETURN\b", cypher_upper):
            raise GuardrailViolation(
                GuardrailViolationType.MISSING_REQUIRED_CLAUSE,
                "Cypher 查询必须包含 RETURN 子句。"
            )

    @classmethod
    def _check_labels(cls, cypher: str) -> None:
        """Check if all node labels are Entity."""
        # Match patterns like (:Entity), (n:Entity), (:Entity {props})
        # Exclude relationship patterns like [:type] by not allowing ] and ) before :
        label_pattern = r"\(([^:\])]*):\s*(\w+)"
        matches = re.finditer(label_pattern, cypher)

        for match in matches:
            label = match.group(2)
            if label not in cls.ALLOWED_LABELS:
                raise GuardrailViolation(
                    GuardrailViolationType.INVALID_LABEL,
                    f"非法的节点标签 '{label}'，仅允许使用 'Entity'。"
                )

    @classmethod
    def _check_relationships(cls, cypher: str) -> None:
        """Check if all relationship types are in the allowed set."""
        # Match patterns like [:流向], [r:流向], [:流向 {props}]
        rel_pattern = r"\[[^:]*:\s*(\w+)"
        matches = re.finditer(rel_pattern, cypher)

        for match in matches:
            rel_type = match.group(1)
            if rel_type not in cls.ALLOWED_RELATIONSHIPS:
                allowed_list = ", ".join(cls.ALLOWED_RELATIONSHIPS)
                raise GuardrailViolation(
                    GuardrailViolationType.INVALID_RELATIONSHIP,
                    f"非法的关系类型 '{rel_type}'，允许的关系类型: {allowed_list}。"
                )
