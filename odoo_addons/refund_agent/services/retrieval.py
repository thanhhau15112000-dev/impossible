"""Truy xuất đoạn văn liên quan đến câu hỏi (Python thuần, không phụ thuộc thư viện).

Mỗi đoạn thành một vector thưa gồm từ và cặp từ đã bỏ dấu, chấm bằng cosine có trọng số IDF.
Đây là khớp theo từ, chưa phải embedding ngữ nghĩa. Muốn dùng embedding thì thay ``search``,
nơi gọi giữ nguyên.
"""

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Passage:
    key: str
    title: str
    text: str


def fold(text: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt, để khách gõ không dấu vẫn tìm được."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(char for char in text if not unicodedata.combining(char))


def _terms(text: str) -> Counter[str]:
    words = re.findall(r"[a-z0-9]+", fold(text))
    return Counter(words + [f"{a} {b}" for a, b in zip(words, words[1:], strict=False)])


def search(query: str, passages: Sequence[Passage], limit: int = 4) -> list[Passage]:
    """Các đoạn khớp nhất, điểm cao trước. Đoạn không chung từ nào thì bỏ."""
    documents = [_terms(f"{item.title} {item.text}") for item in passages]
    seen = Counter(term for terms in documents for term in terms)

    def weigh(terms: Counter[str]) -> dict[str, float]:
        return {term: (1 + math.log(count)) * math.log(1 + len(documents) / (1 + seen[term]))
                for term, count in terms.items()}

    asked = weigh(_terms(query))
    scored = []
    for index, terms in enumerate(documents):
        vector = weigh(terms)
        dot = sum(weight * vector.get(term, 0.0) for term, weight in asked.items())
        if dot:
            scored.append((-dot / math.sqrt(sum(value * value for value in vector.values())), index))
    return [passages[index] for _score, index in sorted(scored)[:limit]]
