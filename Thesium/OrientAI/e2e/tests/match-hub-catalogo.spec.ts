import { expect, test, type Page } from '@playwright/test';
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const catalogPath = join(process.cwd(), 'catalogo-perguntas-match-hub.json');
const reportPath = join(process.cwd(), 'resultado-catalogo.json');

type Pergunta = {
  id: string;
  pergunta: string;
  esperado: string;
  contem: string[];
  naoContem: string[];
};

const catalog = JSON.parse(readFileSync(catalogPath, 'utf8')) as { perguntas: Pergunta[] };

async function entrar(page: Page): Promise<void> {
  await page.goto('/login');
  await page.getByLabel('E-mail').fill('coordenador@thesium.local');
  await page.getByLabel('Senha').fill('Coord@123');
  await page.getByRole('button', { name: 'Entrar' }).click();
  await expect(page).toHaveURL(/\/coordenador$/);
  await page.getByRole('link', { name: 'Match', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Assistente do match' })).toBeVisible();
}

async function perguntar(page: Page, texto: string): Promise<string> {
  const thread = page.locator('.match-chat-thread .pendencia');
  const antes = await thread.count();
  await page.getByLabel('Pergunte sobre grupos, ranking ou regras de TCC').fill(texto);
  await page.getByRole('button', { name: 'Enviar' }).click();
  await expect.poll(async () => thread.count(), { timeout: 60_000 }).toBeGreaterThan(antes);
  await expect(page.getByText('Consultando o ranking…')).toHaveCount(0, { timeout: 60_000 });
  const blocos = await thread.allTextContents();
  const respostas = blocos.filter((bloco) => bloco.includes('Assistente') && !bloco.includes('consultando'));
  return (respostas.at(-1) ?? '').replace(/\s+/g, ' ').trim();
}

test('catálogo de perguntas no match-hub', async ({ page }) => {
  test.setTimeout(8 * 70_000);
  const problemas: string[] = [];
  page.on('response', (response) => {
    if (response.status() >= 500) problemas.push(`${response.status()} ${response.url()}`);
  });
  await entrar(page);

  const resultado: Array<Pergunta & { resposta: string; ok: boolean; falhas: string[] }> = [];
  for (const item of catalog.perguntas) {
    const resposta = await perguntar(page, item.pergunta);
    const falhas: string[] = [];
    const normalizada = resposta.toLowerCase();
    for (const parte of item.contem) {
      if (!normalizada.includes(parte.toLowerCase())) falhas.push(`faltou: ${parte}`);
    }
    for (const parte of item.naoContem) {
      if (normalizada.includes(parte.toLowerCase())) falhas.push(`não podia conter: ${parte}`);
    }
    if (resposta.length < 20) falhas.push('resposta curta demais');
    resultado.push({ ...item, resposta, ok: falhas.length === 0, falhas });
  }

  writeFileSync(reportPath, JSON.stringify({ em: new Date().toISOString(), problemas, resultado }, null, 2));
  const ruins = resultado.filter((item) => !item.ok);
  expect(problemas, problemas.join('\n')).toEqual([]);
  expect(ruins.map((item) => `${item.id}: ${item.falhas.join('; ')} | ${item.resposta.slice(0, 180)}`)).toEqual([]);
});
