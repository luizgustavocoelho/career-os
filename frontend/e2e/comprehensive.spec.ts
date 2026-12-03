import { test, expect } from "@playwright/test";

test.describe("Comprehensive CareerOS Flows", () => {
  const generateEmail = (prefix: string) => `${prefix}-${Date.now()}@example.com`;
  const TEST_PASSWORD = "Test-password-123!";

  async function registerAndLogin(page: import("@playwright/test").Page, email: string, name = "Test User") {
    await page.goto("/login");
    await page.getByLabel("Seu nome", { exact: true }).fill(name);
    await page.getByLabel("E-mail", { exact: true }).fill(email);
    await page.getByLabel("Senha", { exact: true }).fill(TEST_PASSWORD);
    await page.getByRole("button", { name: "Criar meu workspace" }).click();
    await page.waitForURL("**/profile", { timeout: 10000 });
    await expect(page.getByRole("heading", { name: "Career DNA", exact: true })).toBeVisible();
  }

  async function setupCareerDNA(page: import("@playwright/test").Page, role = "Engenheiro de Dados") {
    await page.getByLabel("Cargos desejados", { exact: false }).fill(role);
    await page.getByRole("button", { name: "Salvar Career DNA" }).click();
    await expect(page.getByText("Career DNA salvo")).toBeVisible({ timeout: 5000 });
  }

  test("cadastro e login basico", async ({ page }) => {
    const email = generateEmail("register-login");
    await registerAndLogin(page, email);
    // Verify we're logged in
    await expect(page.getByRole("heading", { name: "Career DNA", exact: true })).toBeVisible();
  });

  test("configuracao e uso de TOTP MFA", async () => {
    test.skip(true, "Requires TOTP library for full automation");
  });

  test.skip("fluxo de recuperacao de senha - full flow", async ({ page }) => {
    const email = generateEmail("pwd-reset");
    await registerAndLogin(page, email);

    // Logout first
    await page.goto("/login");

    // Request password reset
    await page.getByRole("button", { name: "Esqueci a senha" }).click();
    await page.getByLabel("E-mail", { exact: true }).fill(email);
    await page.getByRole("button", { name: "Enviar link de recuperação" }).click();
    await expect(page.getByText(/enviado|verifique seu e-mail/i)).toBeVisible({ timeout: 5000 });

    // In dev, token is logged to file. We can't easily test the full flow without reading the log.
    // But we verify the request endpoint works.
  });

  test.skip("verificacao de e-mail - full flow", async ({ page }) => {
    const email = generateEmail("email-verify");
    await registerAndLogin(page, email);

    // Check verification status
    await page.goto("/settings");
    await expect(page.getByText("E-mail não verificado")).toBeVisible();

    // Request verification email
    await page.getByRole("button", { name: "Reenviar e-mail de verificação" }).click();
    await expect(page.getByText(/enviado|verifique seu e-mail/i)).toBeVisible({ timeout: 5000 });
  });

  test.skip("consentimento de IA - conceder e revogar", async ({ page }) => {
    const email = generateEmail("ai-consent");
    await registerAndLogin(page, email);
    await setupCareerDNA(page);

    // Go to profile settings
    await page.goto("/profile");

    // Find AI consent toggles
    await expect(page.getByText("Consentimento de IA")).toBeVisible();

    // Grant consent for career_coach
    const careerCoachToggle = page.getByLabel("Career Coach (conversas e orientação)");
    await careerCoachToggle.click();
    await expect(page.getByText("Consentimento concedido")).toBeVisible({ timeout: 5000 });

    // Revoke consent
    await careerCoachToggle.click();
    await expect(page.getByText("Consentimento revogado")).toBeVisible({ timeout: 5000 });
  });

  test.skip("desligamento global da IA (kill switch) - admin", async () => {
    // This test would require an admin user
    // Skipping as it needs admin setup
    test.skip(true, "Requires admin user setup");
  });

  test.skip("exclusao de conta (LGPD Art. 18)", async ({ page }) => {
    const email = generateEmail("account-delete");
    await registerAndLogin(page, email);
    await setupCareerDNA(page);

    // Go to settings
    await page.goto("/settings");

    // Click delete account
    await page.getByRole("button", { name: "Excluir conta permanentemente" }).click();

    // Confirm deletion
    await page.getByLabel("Senha", { exact: true }).fill(TEST_PASSWORD);
    await page.getByRole("button", { name: "Confirmar exclusão" }).click();

    // Should redirect to login with success message
    await page.waitForURL("**/login", { timeout: 10000 });
    await expect(page.getByText(/excluída|removida/i)).toBeVisible();
  });

  test.skip("exportacao de dados (portabilidade)", async ({ page }) => {
    const email = generateEmail("data-export");
    await registerAndLogin(page, email);
    await setupCareerDNA(page);

    // Add some data
    await page.goto("/documents");
    // Would need to upload a document for full test

    // Go to settings and export
    await page.goto("/settings");
    await page.getByRole("button", { name: "Exportar todos os dados" }).click();

    // Should download a ZIP file
    // In Playwright, we'd intercept the download
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: "Confirmar exportação" }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toMatch(/careeros-export.*\.zip/);
  });

  test.skip("isolamento de documentos entre usuarios", async ({ page, context }) => {
    const email1 = generateEmail("user1-isolation");
    const email2 = generateEmail("user2-isolation");

    // User 1 creates account and uploads document
    await registerAndLogin(page, email1, "User One");
    await setupCareerDNA(page);

    // Create a second browser context for user 2
    const page2 = await context.newPage();
    await registerAndLogin(page2, email2, "User Two");
    await setupCareerDNA(page2);

    // User 1 uploads a document
    await page.goto("/documents");
    // ... upload logic would go here

    // User 2 should not see User 1's documents
    await page2.goto("/documents");
    // Verify isolation

    await page2.close();
  });

  test.skip("plano de carreira - criar e gerenciar", async ({ page }) => {
    const email = generateEmail("career-plan");
    await registerAndLogin(page, email);
    await setupCareerDNA(page);

    // Go to career plan
    await page.goto("/plan");

    // Create a goal first (prerequisite for plan)
    await page.getByRole("button", { name: "Novo objetivo" }).click();
    await page.getByLabel("Título do objetivo", { exact: true }).fill("Tornar-me Tech Lead");
    await page.getByRole("button", { name: "Criar objetivo" }).click();

    // Now create a plan for that goal
    await page.getByRole("button", { name: "Criar plano" }).click();
    await page.getByLabel("Título do plano", { exact: true }).fill("Plano Tech Lead 2025");
    await page.getByLabel("Horizonte (semanas)", { exact: true }).fill("12");
    await page.getByLabel("Horas por semana", { exact: true }).fill("10");
    await page.getByRole("button", { name: "Criar plano" }).click();

    await expect(page.getByText("Plano Tech Lead 2025")).toBeVisible({ timeout: 5000 });
  });

  test.skip("simulador de entrevistas - criar e iniciar", async ({ page }) => {
    const email = generateEmail("interview-sim");
    await registerAndLogin(page, email);
    await setupCareerDNA(page);

    // Go to interviews
    await page.goto("/interviews");

    // Create new simulation
    await page.getByRole("button", { name: "Nova simulação" }).click();
    await page.getByLabel("Título", { exact: true }).fill("Entrevista Tech Lead");
    await page.getByLabel("Cargo alvo", { exact: true }).fill("Tech Lead");
    await page.getByLabel("Senioridade alvo", { exact: true }).selectOption("lead");
    await page.getByRole("button", { name: "Criar simulação" }).click();

    await expect(page.getByText("Entrevista Tech Lead")).toBeVisible({ timeout: 5000 });

    // Start simulation
    await page.getByRole("button", { name: "Iniciar" }).click();
    await expect(page.getByRole("heading", { name: /pergunta|question/i })).toBeVisible({ timeout: 10000 });
  });

  test.skip("career gap - analisar lacunas", async ({ page }) => {
    const email = generateEmail("career-gap");
    await registerAndLogin(page, email);
    await setupCareerDNA(page);

    // Go to gaps
    await page.goto("/gaps");

    // Create a goal first
    await page.getByRole("button", { name: "Novo objetivo" }).click();
    await page.getByLabel("Título do objetivo", { exact: true }).fill("Senior Data Engineer");
    await page.getByRole("button", { name: "Criar objetivo" }).click();

    // Compute gap
    await page.getByRole("button", { name: "Analisar lacunas" }).click();
    await expect(page.getByText(/lacunas encontradas|gap analysis/i)).toBeVisible({ timeout: 30000 });
  });
});

test.describe("Radar and Job Search (extended)", () => {
  const generateEmail = (prefix: string) => `${prefix}-${Date.now()}@example.com`;
  const TEST_PASSWORD = "Test-password-123!";

  async function registerAndLogin(page: import("@playwright/test").Page, email: string) {
    await page.goto("/login");
    await page.getByLabel("Seu nome", { exact: true }).fill("Radar User");
    await page.getByLabel("E-mail", { exact: true }).fill(email);
    await page.getByLabel("Senha", { exact: true }).fill(TEST_PASSWORD);
    await page.getByRole("button", { name: "Criar meu workspace" }).click();
    await page.waitForURL("**/profile", { timeout: 10000 });
    await expect(page.getByRole("heading", { name: "Career DNA", exact: true })).toBeVisible();
    await page.getByLabel("Cargos desejados", { exact: false }).fill("Engenheiro de Dados");
    await page.getByRole("button", { name: "Salvar Career DNA" }).click();
  }

  test("criar e executar busca salva", async ({ page }) => {
    const email = generateEmail("radar-search");
    await registerAndLogin(page, email);

    await page.goto("/radar");
    await page.getByText("Gerenciar buscas automáticas", { exact: true }).click();
    await page.getByLabel("Nome da busca", { exact: true }).fill("Busca Dados Python");
    await page.getByLabel("Termos de busca", { exact: true }).fill("Python SQL");
    await page.getByLabel("Localização da busca", { exact: true }).fill("São Paulo");
    await page.getByRole("button", { name: "Salvar busca", exact: true }).click();

    await expect(page.getByRole("heading", { name: "Busca Dados Python" })).toBeVisible();

    await page.getByRole("button", { name: "Executar busca", exact: true }).click();
    await expect(page.getByText(/encontradas/i)).toBeVisible({ timeout: 60000 });
  });

  // Jooble-dependent tests are skipped in CI
  test.skip("job card mostra opportunity score", async ({ page }) => {
    const email = generateEmail("radar-score");
    await registerAndLogin(page, email);

    await page.goto("/radar");
    await page.getByText("Gerenciar buscas automáticas", { exact: true }).click();
    await page.getByLabel("Nome da busca", { exact: true }).fill("Busca Score");
    await page.getByLabel("Termos de busca", { exact: true }).fill("Python");
    await page.getByRole("button", { name: "Salvar busca", exact: true }).click();

    await page.getByRole("button", { name: "Executar busca", exact: true }).click();
    await expect(page.getByText(/encontradas/i)).toBeVisible({ timeout: 60000 });

    await expect(page.getByText("Opportunity Score")).toBeVisible();
  });

  test.skip("arquivar e restaurar vagas", async ({ page }) => {
    const email = generateEmail("radar-archive");
    await registerAndLogin(page, email);

    await page.goto("/radar");
    await page.getByText("Gerenciar buscas automáticas", { exact: true }).click();
    await page.getByLabel("Nome da busca", { exact: true }).fill("Busca Archive");
    await page.getByLabel("Termos de busca", { exact: true }).fill("Java");
    await page.getByRole("button", { name: "Salvar busca", exact: true }).click();

    await page.getByRole("button", { name: "Executar busca", exact: true }).click();
    await expect(page.getByText(/encontradas/i)).toBeVisible({ timeout: 60000 });

    const firstCard = page.locator(".job-card").first();
    await firstCard.getByRole("button", { name: "Arquivar vaga", exact: true }).click();
    await expect(firstCard).toHaveCount(0);

    await page.getByLabel("Arquivadas", { exact: true }).check();
    await expect(page.locator(".job-card").first()).toBeVisible();

    await page.locator(".job-card").first().getByRole("button", { name: "Restaurar vaga", exact: true }).click();
    await page.getByLabel("Arquivadas", { exact: true }).uncheck();
    await expect(page.locator(".job-card").first()).toBeVisible();
  });
});