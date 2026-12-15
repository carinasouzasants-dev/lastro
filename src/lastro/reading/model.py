from dataclasses import dataclass, field


class ReadError(Exception):
    """O PDF não pôde ser lido. A mensagem vai para a tela."""


@dataclass(frozen=True)
class Word:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float


@dataclass
class Page:
    number: int
    width: float
    height: float
    words: list[Word] = field(default_factory=list)
    ocr: bool = False

    def lines(self) -> list[str]:
        return [" ".join(w.text for w in line) for line in self.word_lines()]

    def word_lines(self) -> list[list[Word]]:
        """Palavras agrupadas por linha, de cima para baixo e da esquerda para a direita."""
        rows: list[list[Word]] = []
        for w in sorted(self.words, key=lambda w: ((w.y0 + w.y1) / 2, w.x0)):
            mid = (w.y0 + w.y1) / 2
            height = max(w.y1 - w.y0, 1e-6)
            if rows:
                last = rows[-1]
                lmid = sum((x.y0 + x.y1) / 2 for x in last) / len(last)
                if abs(mid - lmid) < height * 0.5:
                    last.append(w)
                    continue
            rows.append([w])
        return [sorted(r, key=lambda w: w.x0) for r in rows]


@dataclass
class PdfDoc:
    pages: list[Page]

    def text(self) -> str:
        return "\n\n".join(f"--- página {p.number + 1} ---\n" + "\n".join(p.lines()) for p in self.pages)
