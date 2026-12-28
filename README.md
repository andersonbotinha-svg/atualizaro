# AtualizaRO

Calculadora judicial independente, sem vínculo com o TJRO. A página pública é estática; os dados de processo e cálculos salvos ficam no armazenamento local do navegador e não são enviados ao repositório.

## Uso

- Abra o site publicado pelo GitHub Pages.
- Preencha os dados e gere a memória em **Imprimir / salvar PDF**.
- Cálculos salvos ficam no navegador e não sincronizam automaticamente entre dispositivos. O PDF pode ser enviado manualmente para a pasta do cliente no Drive.
- O botão de atualização consulta o arquivo público de índices. O app também verifica as séries ao abrir.
- Para uso offline, importe um CSV com as colunas `month,ipca,selic,legal`. As taxas são percentuais mensais, por exemplo `2026-11,0.18,1.05,0.82`. O campo `legal` é obrigatório a partir de `2024-08`.

## Atualização e validação dos índices

Um GitHub Actions agendado consulta diariamente as séries do Banco Central do Brasil (SGS): IPCA **433**, Selic acumulada mensal **4390** e Taxa Legal **29543**. O arquivo `indices.json` é atualizado no repositório quando os dados mudam. A publicação inclui o estado da última consulta. O workflow de sincronização é separado da hospedagem, então a atualização e o teste dos dados podem rodar mesmo antes de habilitar GitHub Pages.

O aplicativo calcula a taxa legal usando diretamente a série **29543**; não deriva a taxa de Selic e IPCA. O cálculo é bloqueado quando a validação oficial falha, as séries mudam, a consulta tem mais de 48 horas ou falta cobertura até o mês necessário. No mês corrente, a última Taxa Legal mensal validada é aplicada proporcionalmente aos dias, conforme o critério configurado.

O cálculo de referência incluído para uso offline é apenas um teste agregado informado (fator `1.116556` e juros `22.8092%`); não substitui a tabela mensal oficial e não é usado para outros períodos. Com os dados SGS consultados em 28/12/2026, o fator IPCA bateu com a referência, mas a série Taxa Legal 29543, rateada pro rata die conforme o critério configurado, totalizou `22.4927%`. No modo conectado, o app usa diretamente a série oficial, mesmo quando o resultado difere do demonstrativo anterior. Confira sempre a metodologia aplicável ao processo.

## Metodologia do cálculo

- Correção pelo produto do IPCA mensal, em meses cheios, do mês da data inicial ao mês anterior à data de corte.
- Juros simples de 12% a.a., pro rata die sobre base de 365, até 29/08/2024.
- A partir de 30/08/2024, Taxa Legal mensal da série SGS 29543, proporcional aos dias do mês.
- Multa calculada sobre principal corrigido mais juros; honorários com base selecionável; penhoras/abatimentos deduzidos depois das verbas.

O resultado é ferramenta de apoio e precisa ser conferido com a decisão, as fontes oficiais e o critério jurídico aplicável ao processo. Não use esta ferramenta como sistema oficial do Tribunal.

## Desenvolvimento

Os testes do script de sincronização usam apenas a biblioteca padrão do Python:

```bash
python -m unittest discover -s tests -v
```
