import { expect, test } from "@playwright/test";
import { fileURLToPath } from "node:url";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));
const ex = (f: string) => path.join(here, "..", "examples", f);
const BOA = ex("nfe_vale_norte_118204.xml");
const OUTRA_EMPRESA = ex("nfe_serra_azul_para_outra_empresa.xml");
const SEM_CADASTRO = ex("nfe_grafica_ponto_certo_sem_cadastro.xml");

test("da nota recebida ao lançamento no ERP", async ({ page, request }) => {
  await page.goto("/");
  await page.getByLabel("E-mail").fill("marina@lastro.dev");
  await page.getByLabel("Senha").fill("demo1234");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page.getByRole("heading", { name: "Caixa de entrada" })).toBeVisible();

  await page.getByTestId("upload-input").setInputFiles([BOA, OUTRA_EMPRESA, SEM_CADASTRO]);
  await expect(page.getByText("3 documento(s) recebido(s)")).toBeVisible();
  await expect(page.getByRole("row")).toHaveCount(4); // cabeçalho + 3 documentos
  await expect(page.getByText("Processando")).toHaveCount(0, { timeout: 30_000 });

  await page.getByRole("tab", { name: /Lançados/ }).click();
  await expect(page.getByRole("button", { name: "Metalúrgica Vale Norte Ltda" })).toBeVisible();

  await page.getByRole("tab", { name: /Precisam de ação/ }).click();
  await expect(page.getByText("A nota é para outra empresa (27.361.584/0001-87).")).toBeVisible();
  await expect(page.getByText("Fornecedor sem cadastro no ERP.")).toBeVisible();

  await page.getByRole("tab", { name: /Lançados/ }).click();
  await page.getByRole("button", { name: "Metalúrgica Vale Norte Ltda" }).click();
  await expect(page.getByText(/lançamento \d+ no ERP/)).toBeVisible();

  const erp = await (await request.get("/erp/payables")).json();
  expect(erp.filter((p: { document_number: string }) => p.document_number === "118204")).toHaveLength(1);

  await page.getByRole("button", { name: "Caixa de entrada" }).first().click();
  await page.getByTestId("upload-input").setInputFiles([BOA]);
  await expect(page.getByText("nfe_vale_norte_118204.xml já tinha sido recebido")).toBeVisible();
});

test("NFS-e escaneada: o modelo erra um dígito, a pessoa corrige e aprova", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("E-mail").fill("marina@lastro.dev");
  await page.getByLabel("Senha").fill("demo1234");
  await page.getByRole("button", { name: "Entrar" }).click();

  await page.getByTestId("upload-input").setInputFiles([ex("nfse_escaneada_conecta_7731.pdf")]);
  await expect(page.getByText("1 documento(s) recebido(s)")).toBeVisible();
  await expect(page.getByText("Não achei no documento: valor do serviço (R$ 2.910,00).")).toBeVisible({ timeout: 60_000 });

  await page.getByRole("button", { name: "CONECTA TELECOM S.A." }).click();
  await expect(page.getByText("O que precisa de atenção")).toBeVisible();
  await page.getByRole("button", { name: /^CNPJ do emitente/ }).click();
  await expect(page.getByTestId("box-emitente_cnpj")).toHaveAttribute("data-selected", "true");

  await page.getByRole("button", { name: /^Valor do serviço/ }).click();
  await page.getByRole("button", { name: "Corrigir campo" }).click();
  const input = page.getByLabel("Novo valor para Valor do serviço");
  await input.fill("2.190,00");
  await input.press("Enter");
  // escaneado: a pessoa conferiu, então a única pendência que sobra é a de conferir o escaneado
  await expect(page.getByText("Não achei no documento")).toHaveCount(0);

  await page.getByRole("button", { name: "Aprovar e lançar" }).click();
  await page.getByRole("button", { name: "Confirmar lançamento" }).click();
  await expect(page.getByText("Lançado").first()).toBeVisible({ timeout: 30_000 });
});
