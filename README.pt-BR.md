# FiscalFixtures BR

**Kit de Ferramentas para Testes de Documentos Fiscais Brasileiros**

[![Tests](https://github.com/moisesz10/FISCALFIXTURES-BR/actions/workflows/tests.yml/badge.svg)](https://github.com/moisesz10/FISCALFIXTURES-BR/actions/workflows/tests.yml)
[![Lint & Typecheck](https://github.com/moisesz10/FISCALFIXTURES-BR/actions/workflows/lint.yml/badge.svg)](https://github.com/moisesz10/FISCALFIXTURES-BR/actions/workflows/lint.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

> **Read in English:** [README.md](README.md)

**FiscalFixtures BR** é um toolkit open-source em Python que fornece documentos XML fiscais brasileiros **fictícios**, fixtures reutilizáveis para testes, utilitários de geração determinística de NF-e, validação XML segura e cenários de teste automatizados.

> **Aviso Importante — Apenas Dados de Teste:** Todas as fixtures e documentos gerados utilizam dados 100% fictícios e marcação de homologação (`tpAmb=2`). Eles **não** são documentos autorizados pela SEFAZ e jamais devem ser utilizados em emissão fiscal de produção.

---

## Por que usar o FiscalFixtures BR?

Desenvolvedores de ERPs, sistemas contábeis, e-commerces e integrações fiscais no Brasil gastam muito tempo montando XMLs e reproduzindo casos de borda (XML malformado, campos ausentes, tipos numéricos inválidos, Simples Nacional vs. Regime Normal, frete/descontos).

O FiscalFixtures BR resolve isso oferecendo:

- **Biblioteca de Fixtures XML Fictícias:** XMLs NF-e 4.00 válidos e intencionalmente inválidos prontos para uso.
- **Suporte a CNPJ Numérico e Alfanumérico:** Valida e gera tanto CNPJs numéricos tradicionais quanto o novo formato alfanumérico de julho/2026 (`[A-Z0-9]{12}[0-9]{2}`, módulo 11 ASCII-48 da Receita Federal, ex.: `00.000.000/E08G-12`).
- **Gerador Determinístico de NF-e:** Gere XMLs NF-e 4.00 customizáveis com suporte a `seed` para testes reprodutíveis.
- **Validador XML Seguro em Múltiplas Etapas:** Distingue entre boa formação XML, validação estrutural de NF-e e validação XSD local opcional com proteção contra XXE/DTD.
- **Cenários de Teste Reutilizáveis:** Cenários padronizados (`valid_xml`, `malformed_xml`, `missing_required_field`, `invalid_numeric_value`, `missing_namespace`, `xxe_payload`, etc.).
- **CLI Intuitiva (`fiscalfixtures`):** Liste fixtures, gere XMLs e valide arquivos direto no terminal.

---

## Documentos Suportados

| Documento | Status | Observações |
| --- | --- | --- |
| **NF-e (Modelo 55, Layout 4.00)** | Suportado (`v0.1.0`) | Fixtures, gerador e validador estrutural |
| **NFC-e (Modelo 65)** | Planejado (`v0.5.0`) | Estrutura de diretórios preparada |
| **CT-e (Modelo 57)** | Planejado (Futuro) | Estrutura de diretórios preparada |
| **MDF-e (Modelo 58)** | Planejado (Futuro) | Item do roadmap |

---

## Instalação

```bash
pip install fiscalfixtures-br
```

Ou instale a partir do código-fonte para desenvolvimento local:

Para desenvolvimento local com `uv`:

```bash
git clone https://github.com/moisesz10/FISCALFIXTURES-BR.git
cd FISCALFIXTURES-BR
uv sync --all-extras
```

---

## Início Rápido

### 1. Carregar uma Fixture

```python
from fiscalfixtures.fixtures import load_fixture, get_fixture_metadata

xml = load_fixture("nfe/basic")
meta = get_fixture_metadata("nfe/basic")
print(meta.document_type, meta.layout_version)
```

### 2. Validar um XML

```python
from fiscalfixtures.validators import validate_xml

result = validate_xml("examples/nfe/basic.xml")
print(result.is_valid)  # True
print(result.validation_stage)  # "completed"
print(result.errors)  # []
```

### 3. Gerar uma NF-e ou NFC-e Fictícia

```python
from fiscalfixtures.generators import NFCeGenerator, NFeGenerator

nfe_xml = NFeGenerator(seed=42).generate(scenario="multiple_products", products=3)
nfce_xml = NFCeGenerator(seed=42).generate(scenario="basic")
```

### 4. Fixtures Automáticas no `pytest` (Zero Config)

Ao instalar `fiscalfixtures-br`, o plugin `pytest11` registra fixtures prontas automaticamente:

```python
def test_meu_parser(nfe_basic_xml, nfe_alphanumeric_cnpj_xml, nfce_basic_xml, validate_fiscal_xml):
    assert validate_fiscal_xml(nfe_basic_xml).is_valid
    assert validate_fiscal_xml(nfe_alphanumeric_cnpj_xml).is_valid
    assert validate_fiscal_xml(nfce_basic_xml).document_type == "NFC-e"
```

---

## Uso via CLI

```bash
# Listar fixtures disponíveis
fiscalfixtures list

# Exibir metadados de uma fixture
fiscalfixtures info nfe/basic

# Gerar um XML NF-e fictício de forma determinística
fiscalfixtures generate nfe --scenario basic --seed 42 --output sample.xml

# Validar um arquivo XML (opcionalmente com um XSD local verificado)
fiscalfixtures validate sample.xml
fiscalfixtures validate sample.xml --xsd caminho/para/nfe_v4.00.xsd

# Listar cenários de teste reutilizáveis
fiscalfixtures scenarios

# Consultar versões de schemas suportadas e disponibilidade local
fiscalfixtures schemas

# Exibir versão instalada
fiscalfixtures version
```

---

## Executando Testes e Qualidade

```bash
uv run pytest --cov=fiscalfixtures --cov-report=term-missing
uv run ruff check src tests
uv run mypy src tests
```

---

## Segurança

- **Proteção contra XXE e DTD:** Entidades externas, carregamento de DTD e acesso à rede são desabilitados no `lxml`. Declarações `<!DOCTYPE` e `<!ENTITY` são rejeitadas explicitamente.
- **Prevenção contra Path Traversal:** IDs de fixtures são validados por regex restritiva e os caminhos resolvidos são verificados para permanecer dentro do diretório do pacote.
- **Proibido Dados Fiscais Reais:** Nunca envie XMLs reais de NF-e, CNPJs/CPFs reais de clientes ou certificados digitais (`.pfx`/`.p12`).

Consulte [SECURITY.md](SECURITY.md) para reportar vulnerabilidades.

---

## Contribuição e Licença

Contribuições são muito bem-vindas! Leia [CONTRIBUTING.md](CONTRIBUTING.md) e nosso [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

Distribuído sob a [Licença MIT](LICENSE).
