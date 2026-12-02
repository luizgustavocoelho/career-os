import { test, expect } from "@playwright/test";

test.describe("Radar and Job Search", () => {
  async function registerAndLogin(page: import("@playwright/test").Page, email: string, password: string) {
    await page.goto("/login");
    await page.getByLabel("Seu nome", { exact: true }).fill("Radar User");
    await page.getByLabel("E-mail", { exact: true }).fill(email);
    await page.getByLabel("Senha", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Criar meu workspace" }).click();
    await page.waitForURL("**/profile", { timeout: 10000 });
    await expect(page.getByRole("heading", { name: "Career DNA", exact: true })).toBeVisible();
    // No logout needed - fresh browser context per test
  }

  test("create and run saved search", async ({ page }) => {
    const email = `radar-search-${Date.now()}@example.com`;
    const password = "Radar-search-test-123!";

    await registerAndLogin(page, email, password);

    // Set up Career DNA
    await page.getByLabel("Cargos desejados", { exact: false }).fill("Engenheiro de Dados");
    await page.getByRole("button", { name: "Salvar Career DNA" }).click();

    // Create saved search
    await page.goto("/radar");
    await page.getByText("Gerenciar buscas automáticas", { exact: true }).click();
    await page.getByLabel("Nome da busca", { exact: true }).fill("Busca Dados Python");
    await page.getByLabel("Termos de busca", { exact: true }).fill("Python SQL");
    await page.getByLabel("Localização da busca", { exact: true }).fill("São Paulo");
    await page.getByRole("button", { name: "Salvar busca", exact: true }).click();

    await expect(page.getByRole("heading", { name: "Busca Dados Python" })).toBeVisible();

    // Run search
    await page.getByRole("button", { name: "Executar busca", exact: true }).click();
    await expect(page.getByText(/encontradas/i)).toBeVisible({ timeout: 60000 });
  });

  // Tests below require Jooble API key to return real job results.
  // They are skipped in CI/dev without external API configuration.
  test.skip("job card shows opportunity score", async ({ page }) => {
    const email = `radar-score-${Date.now()}@example.com`;
    const password = "Radar-score-test-123!";

    await registerAndLogin(page, email, password);

    await page.getByLabel("Cargos desejados", { exact: false }).fill("Desenvolvedor");
    await page.getByRole("button", { name: "Salvar Career DNA" }).click();

    await page.goto("/radar");
    await page.getByText("Gerenciar buscas automáticas", { exact: true }).click();
    await page.getByLabel("Nome da busca", { exact: true }).fill("Busca Score");
    await page.getByLabel("Termos de busca", { exact: true }).fill("Python");
    await page.getByRole("button", { name: "Salvar busca", exact: true }).click();

    await page.getByRole("button", { name: "Executar busca", exact: true }).click();
    await expect(page.getByText(/encontradas/i)).toBeVisible({ timeout: 60000 });

    // Check job cards have opportunity score
    await expect(page.getByText("Opportunity Score")).toBeVisible();
  });

  test.skip("archive and restore jobs", async ({ page }) => {
    const email = `radar-archive-${Date.now()}@example.com`;
    const password = "Radar-archive-test-123!";

    await registerAndLogin(page, email, password);

    await page.getByLabel("Cargos desejados", { exact: false }).fill("Engenheiro");
    await page.getByRole("button", { name: "Salvar Career DNA" }).click();

    await page.goto("/radar");
    await page.getByText("Gerenciar buscas automáticas", { exact: true }).click();
    await page.getByLabel("Nome da busca", { exact: true }).fill("Busca Archive");
    await page.getByLabel("Termos de busca", { exact: true }).fill("Java");
    await page.getByRole("button", { name: "Salvar busca", exact: true }).click();

    await page.getByRole("button", { name: "Executar busca", exact: true }).click();
    await expect(page.getByText(/encontradas/i)).toBeVisible({ timeout: 60000 });

    // Archive first job
    const firstCard = page.locator(".job-card").first();
    await firstCard.getByRole("button", { name: "Arquivar vaga", exact: true }).click();
    await expect(firstCard).toHaveCount(0);

    // View archived
    await page.getByLabel("Arquivadas", { exact: true }).check();
    await expect(page.locator(".job-card").first()).toBeVisible();

    // Restore
    await page.locator(".job-card").first().getByRole("button", { name: "Restaurar vaga", exact: true }).click();
    await page.getByLabel("Arquivadas", { exact: true }).uncheck();
    await expect(page.locator(".job-card").first()).toBeVisible();
  });

  test.skip("job detail view and pipeline integration", async ({ page }) => {
    const email = `radar-detail-${Date.now()}@example.com`;
    const password = "Radar-detail-test-123!";

    await registerAndLogin(page, email, password);

    await page.getByLabel("Cargos desejados", { exact: false }).fill("Cientista de Dados");
    await page.getByRole("button", { name: "Salvar Career DNA" }).click();

    await page.goto("/radar");
    await page.getByText("Gerenciar buscas automáticas", { exact: true }).click();
    await page.getByLabel("Nome da busca", { exact: true }).fill("Busca Detail");
    await page.getByLabel("Termos de busca", { exact: true }).fill("Python Machine Learning");
    await page.getByRole("button", { name: "Salvar busca", exact: true }).click();

    await page.getByRole("button", { name: "Executar busca", exact: true }).click();
    await expect(page.getByText(/encontradas/i)).toBeVisible({ timeout: 60000 });

    // Click on job
    await page.locator(".job-card").first().getByRole("link").click();

    // Should show job detail with tabs
    await expect(page.getByRole("tab", { name: "Detalhes" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "Timeline" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "Mensagens" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "Entrevistas" })).toBeVisible();

    // Apply
    await page.getByRole("button", { name: "Já me candidatei" }).click();
    await expect(page.getByLabel("Etapa do pipeline")).toHaveValue("applied");
  });

  test.skip("follow-up reminders", async ({ page }) => {
    const email = `radar-followup-${Date.now()}@example.com`;
    const password = "Radar-followup-test-123!";

    await registerAndLogin(page, email, password);

    await page.getByLabel("Cargos desejados", { exact: false }).fill("Analista");
    await page.getByRole("button", { name: "Salvar Career DNA" }).click();

    await page.goto("/radar");
    await page.getByText("Gerenciar buscas automáticas", { exact: true }).click();
    await page.getByLabel("Nome da busca", { exact: true }).fill("Busca Followup");
    await page.getByLabel("Termos de busca", { exact: true }).fill("Dados");
    await page.getByRole("button", { name: "Salvar busca", exact: true }).click();

    await page.getByRole("button", { name: "Executar busca", exact: true }).click();
    await expect(page.getByText(/encontradas/i)).toBeVisible({ timeout: 60000 });

    await page.locator(".job-card").first().getByRole("link").click();
    await page.getByRole("button", { name: "Já me candidatei" }).click();

    // Check follow-up appears
    await page.getByRole("tab", { name: "Timeline" }).click();
    await expect(page.locator(".follow-item").first()).toBeVisible();
  });

  test.skip("search frequency and scheduling", async ({ page }) => {
    const email = `radar-schedule-${Date.now()}@example.com`;
    const password = "Radar-schedule-test-123!";

    await registerAndLogin(page, email, password);

    await page.goto("/radar");
    await page.getByText("Gerenciar buscas automáticas", { exact: true }).click();
    await page.getByLabel("Nome da busca", { exact: true }).fill("Busca Agendada");
    await page.getByLabel("Termos de busca", { exact: true }).fill("React");
    await page.getByLabel("Frequência", { exact: true }).selectOption("daily");
    await page.getByRole("button", { name: "Salvar busca", exact: true }).click();

    await expect(page.getByText("diária")).toBeVisible();

    // Change frequency
    await page.getByLabel("Frequência", { exact: true }).selectOption("weekly");
    await page.getByRole("button", { name: "Salvar busca", exact: true }).click();
    await expect(page.getByText("semanal")).toBeVisible();
  });

  test.skip("disable and enable search", async ({ page }) => {
    const email = `radar-disable-${Date.now()}@example.com`;
    const password = "Radar-disable-test-123!";

    await registerAndLogin(page, email, password);

    await page.goto("/radar");
    await page.getByText("Gerenciar buscas automáticas", { exact: true }).click();
    await page.getByLabel("Nome da busca", { exact: true }).fill("Busca Disable");
    await page.getByLabel("Termos de busca", { exact: true }).fill("Go");
    await page.getByRole("button", { name: "Salvar busca", exact: true }).click();

    // Disable
    await page.getByRole("button", { name: "Desativar", exact: true }).click();
    await expect(page.getByText("desativada")).toBeVisible();

    // Enable
    await page.getByRole("button", { name: "Ativar", exact: true }).click();
    await expect(page.getByText("ativa")).toBeVisible();
  });
});