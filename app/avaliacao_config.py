"""Perguntas e escala da avaliacao de desempenho (conforme AVALIACAO DE DESEMPENHO.docx)."""

ESCALA = [
    (0, 2, "Muito abaixo do esperado"),
    (3, 4, "Abaixo do esperado"),
    (5, 6, "Regular"),
    (7, 8, "Bom"),
    (9, 10, "Excelente"),
]

PERGUNTAS = [
    "O colaborador demonstra comprometimento e responsabilidade com suas atividades e obrigações?",
    "Cumpre os horários, demonstra pontualidade e respeita as normas e os procedimentos da empresa?",
    "Executa suas atividades com qualidade, atenção e cuidado, evitando erros e retrabalhos?",
    "Demonstra produtividade e empenho para alcançar os resultados e cumprir as metas estabelecidas?",
    "Demonstra iniciativa e proatividade na resolução de problemas e realização de suas atividades?",
    "Mantém um bom relacionamento com colegas, líderes e demais setores da empresa, contribuindo para um ambiente de respeito e colaboração?",
    "Demonstra ética, honestidade, transparência e respeito em suas atitudes e decisões, seguindo os princípios da empresa?",
    "Demonstra identificação e alinhamento com a cultura e os valores da Transrota, colocando esses princípios em prática no dia a dia?",
    "Age com responsabilidade, discrição e respeito às informações, aos colegas, à liderança e à empresa?",
    "Demonstra disposição para aprender, receber orientações e desenvolver novas habilidades, contribuindo para seu crescimento profissional?",
]

TEXTOS = [
    ("pontos_fortes", "Pontos fortes", "Quais são as principais qualidades e contribuições deste colaborador para a equipe?"),
    ("pontos_desenvolver", "Pontos a desenvolver", "Quais comportamentos ou competências precisam de melhoria?"),
    ("reconhecimento", "Reconhecimento", "Qual característica deste colaborador faz a diferença na Transrota?"),
]


def classificar(nota: float) -> str:
    for minimo, maximo, rotulo in ESCALA:
        if minimo <= int(nota + 0.5) <= maximo:
            return rotulo
    return ""
