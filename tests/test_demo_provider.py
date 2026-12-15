import json

import pytest

from lastro.extraction.schemas import Classificacao, NFSeExtraction
from lastro.llm.demo import demo_provider
from lastro.llm.provider import LlmBadOutput


def test_responde_pelo_marcador(tmp_path):
    g = tmp_path / "g.json"
    g.write_text(json.dumps([{"arquivo": "x.pdf", "marcadores": ["46.205.718/0001-15"],
                              "resposta_do_modelo": {"numero": "7731", "valor_servico": "R$ 2.910,00"}}]))
    p = demo_provider(g)
    assert_raises = pytest.raises(LlmBadOutput)
    with assert_raises:  # marcador fora do bloco do documento não conta
        p.generate_json("regra com 46.205.718/0001-15\n<documento>\noutro\n</documento>", NFSeExtraction)
    r = p.generate_json("regras\n<documento>\n... CNPJ: 46.205.718/0001-15 ...\n</documento>", NFSeExtraction)
    assert r.data["numero"]["valor"] == "7731" and r.data["iss_retido"] == {"valor": None, "trecho": None}
    assert p.generate_json("qualquer", Classificacao).data == {"tipo": "outro"}
    with pytest.raises(LlmBadOutput):
        p.generate_json("outro documento", NFSeExtraction)
