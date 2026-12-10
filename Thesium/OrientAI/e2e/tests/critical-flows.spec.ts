import { expect, test, type Page } from '@playwright/test';

const COORD_EMAIL = 'coordenador@thesium.local';
const COORD_PASSWORD = 'Coord@123';

// Chromium registra 4xx no console ("Failed to load resource"). Os casos de erro
// desta suíte provocam 400 de propósito. 5xx continua falha, pelo listener de response
// e porque o filtro abaixo não cobre status 5xx.
const BROWSER_4XX = /Failed to load resource: the server responded with a status of 4\d\d/;

let problems: string[] = [];

test.beforeEach(async ({ page }) => {
  problems = [];
  page.on('pageerror', (error) => {
    problems.push(`pageerror: ${error.message}`);
  });
  page.on('console', (msg) => {
    if (msg.type() !== 'error') return;
    const text = msg.text();
    if (text.includes('favicon')) return;
    if (BROWSER_4XX.test(text)) return;
    problems.push(`console: ${text}`);
  });
  page.on('response', (response) => {
    if (response.status() < 500) return;
    problems.push(`${response.status()} ${response.url()}`);
  });
  await page.goto('/login');
});

test.afterEach(async () => {
  expect(problems, problems.join('\n')).toEqual([]);
});

async function entrar(page: Page, email: string, senha: string): Promise<void> {
  await page.getByLabel('E-mail').fill(email);
  await page.getByLabel('Senha').fill(senha);
  await page.getByRole('button', { name: 'Entrar' }).click();
}

async function entrarNoPainel(page: Page): Promise<void> {
  await entrar(page, COORD_EMAIL, COORD_PASSWORD);
  await expect(page).toHaveURL(/\/coordenador$/);
}

test('login do coordenador abre o painel', async ({ page }) => {
  await entrarNoPainel(page);
  await expect(page.getByRole('heading', { name: 'Painel do Coordenador' })).toBeVisible();
});

test('login com senha errada permanece na tela e mostra o erro', async ({ page }) => {
  await entrar(page, COORD_EMAIL, 'senha-errada');
  await expect(page.getByText('Credenciais inválidas.')).toBeVisible();
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole('heading', { name: 'Entrar' })).toBeVisible();
});

test('coordenação cadastra um aluno novo', async ({ page }) => {
  const email = `e2e.${Date.now()}@orientai.local`;
  await entrarNoPainel(page);
  await page.getByRole('link', { name: 'Usuários' }).click();
  await expect(page.getByRole('heading', { name: 'Usuários' })).toBeVisible();
  await page.getByRole('button', { name: '+ Novo' }).click();
  await page.getByLabel('Nome').fill('Aluno E2E');
  await page.getByRole('textbox', { name: 'E-mail' }).fill(email);
  await page.getByLabel('Senha temporária').fill('Temp@123456');
  await page.getByRole('button', { name: 'Salvar' }).click();
  await expect(page.getByText('Usuário criado')).toBeVisible();
  await page.getByLabel('Pesquisar').fill(email);
  await page.getByRole('button', { name: 'Buscar' }).click();
  await expect(page.getByText(email)).toBeVisible();
});

test('cadastro recusa e-mail que já existe', async ({ page }) => {
  await entrarNoPainel(page);
  await page.getByRole('link', { name: 'Usuários' }).click();
  await page.getByRole('button', { name: '+ Novo' }).click();
  await page.getByLabel('Nome').fill('Coordenação duplicada');
  await page.getByRole('textbox', { name: 'E-mail' }).fill(COORD_EMAIL);
  await page.getByLabel('Senha temporária').fill('Temp@123456');
  await page.getByRole('button', { name: 'Salvar' }).click();
  await expect(page.getByText('E-mail já cadastrado.')).toBeVisible();
});

test('match de um grupo mostra o ranking por embeddings', async ({ page }) => {
  await entrarNoPainel(page);
  await page.getByRole('link', { name: 'Match', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Match', exact: true })).toBeVisible();
  await page.getByRole('link', { name: /Chatbot de Atendimento ao Aluno/ }).click();
  await expect(page.getByRole('heading', { name: 'Resultado do Match', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Gerar / reprocessar' }).click();
  await expect(page.getByText('Sugestões geradas')).toBeVisible();
  await expect(page.getByText(/Profa\. Ana Souza/)).toBeVisible();
});

test('gerar match de grupo inexistente mostra o erro da API', async ({ page }) => {
  await entrarNoPainel(page);
  await page.goto('/matches/00000000-0000-0000-0000-000000000000');
  await expect(page.getByRole('heading', { name: 'Resultado do Match', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Gerar / reprocessar' }).click();
  await expect(page.getByText('must not be empty')).toBeVisible();
});

test('chat responde grupos sem orientador', async ({ page }) => {
  await entrarNoPainel(page);
  await page.getByRole('link', { name: 'Match', exact: true }).click();
  await page.getByLabel('Pergunte sobre grupos, ranking ou regras de TCC').fill(
    'Quais grupos ainda não têm orientador?',
  );
  await page.getByRole('button', { name: 'Enviar' }).click();
  await expect(page.getByText(/sem orientador/i).first()).toBeVisible();
});

test('chat recusa assunto fora do TCC', async ({ page }) => {
  await entrarNoPainel(page);
  await page.getByRole('link', { name: 'Match', exact: true }).click();
  await page.getByLabel('Pergunte sobre grupos, ranking ou regras de TCC').fill(
    'Qual a capital da França?',
  );
  await page.getByRole('button', { name: 'Enviar' }).click();
  await expect(page.getByText('foge do ciclo de TCC')).toBeVisible();
});
