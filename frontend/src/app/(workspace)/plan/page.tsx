"use client";
import { useState } from "react";
import { Plus, Trash2, Clock, CheckCircle2, Target, AlertTriangle, CalendarDays } from "lucide-react";
import { api, post, put, del } from "@/lib/api";
import { CareerPlanResponse, CareerPlanMilestoneResponse, CareerPlanResource } from "@/lib/types";
import {
  Empty,
  ErrorBox,
  Heading,
  Loading,
  useLoad,
  StatusIndicator,
  VisuallyHidden,
  Field,
} from "@/components/ui";

export default function CareerPlanPage() {
  const goals = useLoad<{ goals: { id: string; title: string; is_active: boolean }[] }>("/career-goals");
  const plans = useLoad<CareerPlanResponse[]>("/career-plans");
  const [selectedPlanId, setSelectedPlanId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState({ goal_id: "", title: "", description: "", horizon_weeks: 12, hours_per_week: 10, budget: null as number | null | string });
  const [milestones, setMilestones] = useState<CareerPlanMilestoneResponse[]>([]);
  const [showAddMilestone, setShowAddMilestone] = useState<string | null>(null);
  const [milestoneForms, setMilestoneForms] = useState<Record<string, Partial<CareerPlanMilestoneResponse>>>({});

  const selectedPlan = plans.data?.find((p) => p.id === selectedPlanId);

  async function loadMilestones(planId: string) {
    try {
      const data = await api<CareerPlanMilestoneResponse[]>(`/career-plans/${planId}/milestones`);
      setMilestones(data);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function run(fn: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const handleCreatePlan = async (e: React.FormEvent) => {
    e.preventDefault();
    await run(async () => {
      const newPlan = await post<CareerPlanResponse>("/career-plans", createForm);
      plans.reload();
      setSelectedPlanId(newPlan.id);
      setShowCreate(false);
      setCreateForm({ goal_id: "", title: "", description: "", horizon_weeks: 12, hours_per_week: 10, budget: null });
      await loadMilestones(newPlan.id);
    });
  };

  const handleUpdatePlan = async (planId: string, body: Partial<CareerPlanResponse>) => {
    await run(async () => {
      await put(`/career-plans/${planId}`, { ...body, version: selectedPlan?.version });
      plans.reload();
      if (body.status) await loadMilestones(planId);
    });
  };

  const handleDeletePlan = async (planId: string) => {
    if (!confirm("Excluir este plano e todos os seus marcos?")) return;
    await run(async () => {
      await del(`/career-plans/${planId}`);
      plans.reload();
      if (selectedPlanId === planId) {
        setSelectedPlanId(null);
        setMilestones([]);
      }
    });
  };

  const handleAddMilestone = async (planId: string, form: Partial<CareerPlanMilestoneResponse>) => {
    await run(async () => {
      const newMilestone = await post<CareerPlanMilestoneResponse>(`/career-plans/${planId}/milestones`, form);
      setMilestones([...milestones, newMilestone]);
      setShowAddMilestone(null);
      setMilestoneForms({ ...milestoneForms, [planId]: {} });
    });
  };

  const handleUpdateMilestone = async (planId: string, milestoneId: string, body: Partial<CareerPlanMilestoneResponse>) => {
    await run(async () => {
      const m = milestones.find((m) => m.id === milestoneId);
      if (!m) return;
      await put(`/career-plans/${planId}/milestones/${milestoneId}`, { ...body, version: m.version });
      setMilestones(milestones.map((m) => (m.id === milestoneId ? { ...m, ...body } : m)));
    });
  };

  const handleDeleteMilestone = async (planId: string, milestoneId: string) => {
    if (!confirm("Excluir este marco?")) return;
    await run(async () => {
      await del(`/career-plans/${planId}/milestones/${milestoneId}`);
      setMilestones(milestones.filter((m) => m.id !== milestoneId));
    });
  };

  const handleCompleteMilestone = async (planId: string, milestoneId: string, evidenceId?: string) => {
    await run(async () => {
      const updated = await post<CareerPlanMilestoneResponse>(`/career-plans/${planId}/milestones/${milestoneId}/complete`, { evidence_id: evidenceId });
      setMilestones(milestones.map((m) => (m.id === milestoneId ? updated : m)));
      plans.reload();
    });
  };

  const handleReopenMilestone = async (planId: string, milestoneId: string) => {
    await run(async () => {
      const updated = await post<CareerPlanMilestoneResponse>(`/career-plans/${planId}/milestones/${milestoneId}/reopen`);
      setMilestones(milestones.map((m) => (m.id === milestoneId ? updated : m)));
      plans.reload();
    });
  };

  const getStatusLabel = (status: string) => {
    switch (status) {
      case "draft": return "Rascunho";
      case "active": return "Ativo";
      case "paused": return "Pausado";
      case "completed": return "Concluído";
      default: return status;
    }
  };

  const getMilestoneStatusLabel = (status: string) => {
    switch (status) {
      case "pending": return "Pendente";
      case "in_progress": return "Em andamento";
      case "completed": return "Concluído";
      case "skipped": return "Ignorado";
      default: return status;
    }
  };

  const getMilestoneStatusType = (status: string) => {
    switch (status) {
      case "completed": return "success";
      case "in_progress": return "running";
      case "skipped": return "warning";
      default: return "pending";
    }
  };

  const totalEstimatedWeeks = milestones.reduce((sum, m) => sum + m.estimated_weeks, 0);
  const completedCount = milestones.filter((m) => m.status === "completed").length;
  const inProgressCount = milestones.filter((m) => m.status === "in_progress").length;

  return (
    <>
      <Heading
        eyebrow="ORGANIZE SUA EVOLUÇÃO"
        title="Plano de Carreira"
        description="Crie marcos, acompanhe progresso e conecte evidências reais. Funciona sem IA com templates básicos."
      >
        <StatusIndicator status="info" label="M04 — Plano de carreira com horizonte" />
      </Heading>

      <ErrorBox message={error || plans.error} />

      {!plans.data ? (
        <Loading />
      ) : (
        <div className="plan-layout">
          <aside className="panel plan-list" aria-label="Planos de carreira">
            <div className="section-heading">
              <h3>Seus Planos</h3>
              <button className="button" onClick={() => setShowCreate(true)}>
                <Plus size={15} aria-hidden="true" />
                Novo plano
              </button>
            </div>

            {showCreate && (
              <form className="stack" onSubmit={handleCreatePlan} aria-labelledby="create-plan-heading">
                <h4 id="create-plan-heading">Novo Plano de Carreira</h4>
                <Field label="Objetivo de carreira">
                  <select
                    required
                    value={createForm.goal_id}
                    onChange={(e) => setCreateForm({ ...createForm, goal_id: e.target.value })}
                  >
                    <option value="">Selecione um objetivo</option>
                    {goals.data?.goals.map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.title} {g.is_active && "(ativo)"}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label="Título do plano">
                  <input
                    required
                    placeholder="Ex.: Transição para Engenharia de Dados em 6 meses"
                    value={createForm.title}
                    onChange={(e) => setCreateForm({ ...createForm, title: e.target.value })}
                  />
                </Field>
                <Field label="Descrição">
                  <textarea
                    rows={2}
                    placeholder="Contexto, restrições, motivação..."
                    value={createForm.description}
                    onChange={(e) => setCreateForm({ ...createForm, description: e.target.value })}
                  />
                </Field>
                <div className="form-grid">
                  <Field label="Horizonte (semanas)">
                    <input
                      type="number"
                      min={1}
                      max={104}
                      value={createForm.horizon_weeks}
                      onChange={(e) => setCreateForm({ ...createForm, horizon_weeks: Number(e.target.value) })}
                    />
                  </Field>
                  <Field label="Horas/semana disponíveis">
                    <input
                      type="number"
                      min={1}
                      max={60}
                      value={createForm.hours_per_week}
                      onChange={(e) => setCreateForm({ ...createForm, hours_per_week: Number(e.target.value) })}
                    />
                  </Field>
                  <Field label="Orçamento (opcional)">
                    <input
                      type="number"
                      min={0}
                      step={0.01}
                      placeholder="0"
                      value={createForm.budget ?? ""}
                      onChange={(e) => setCreateForm({ ...createForm, budget: e.target.value ? Number(e.target.value) : null })}
                    />
                  </Field>
                </div>
                <div className="button-row">
                  <button type="submit" className="button primary" disabled={busy}>
                    Criar plano
                  </button>
                  <button type="button" className="button" onClick={() => setShowCreate(false)} disabled={busy}>
                    Cancelar
                  </button>
                </div>
              </form>
            )}

            {plans.data?.length === 0 && !showCreate && (
              <div className="plan-empty" role="status">
                <Target size={32} aria-hidden="true" />
                <h3>Nenhum plano criado</h3>
                <p>Defina um objetivo de carreira e crie seu primeiro plano para começar.</p>
                <button className="button" onClick={() => setShowCreate(true)}>
                  <Plus size={15} aria-hidden="true" />
                  Criar primeiro plano
                </button>
              </div>
            )}

            {plans.data?.map((p) => (
              <button
                key={p.id}
                className={`plan-item ${selectedPlanId === p.id ? "active" : ""}`}
                onClick={() => {
                  setSelectedPlanId(p.id);
                  loadMilestones(p.id);
                }}
                aria-pressed={selectedPlanId === p.id}
              >
                <div className="plan-item-header">
                  <strong>{p.title}</strong>
                  <StatusIndicator
                    status={p.status === "active" ? "success" : p.status === "completed" ? "success" : p.status === "paused" ? "warning" : "pending"}
                    label={getStatusLabel(p.status)}
                  />
                </div>
                <small>{p.goal_id === goals.data?.goals.find((g) => g.is_active)?.id ? "Objetivo ativo" : "Objetivo vinculado"}</small>
                <div className="plan-meta">
                  <span><Clock size={12} aria-hidden="true" /> {p.horizon_weeks} sem</span>
                  <span><CalendarDays size={12} aria-hidden="true" /> {p.hours_per_week}h/sem</span>
                </div>
              </button>
            ))}

            {selectedPlan && (
              <div className="plan-actions">
                <button
                  className="button"
                  disabled={busy}
                  onClick={() => handleUpdatePlan(selectedPlan.id, { status: selectedPlan.status === "active" ? "paused" : "active" })}
                >
                  {selectedPlan.status === "active" ? "Pausar" : "Ativar"} plano
                </button>
                <button
                  className="button danger"
                  disabled={busy}
                  onClick={() => handleDeletePlan(selectedPlan.id)}
                >
                  Excluir plano
                </button>
              </div>
            )}
          </aside>

          <section className="panel plan-detail" aria-labelledby="plan-detail-heading">
            {selectedPlan ? (
              <>
                <div className="section-heading">
                  <div>
                    <h3 id="plan-detail-heading">{selectedPlan.title}</h3>
                    <p>{selectedPlan.description || "Sem descrição"}</p>
                  </div>
                  <StatusIndicator
                    status={selectedPlan.status === "active" ? "success" : selectedPlan.status === "completed" ? "success" : selectedPlan.status === "paused" ? "warning" : "pending"}
                    label={getStatusLabel(selectedPlan.status)}
                  />
                </div>

                <div className="plan-summary" role="status" aria-label="Resumo do plano">
                  <div className="summary-stat">
                    <strong>{totalEstimatedWeeks}</strong>
                    <span>Semanas estimadas</span>
                  </div>
                  <div className="summary-stat">
                    <strong>{selectedPlan.horizon_weeks}</strong>
                    <span>Horizonte do plano</span>
                  </div>
                  <div className="summary-stat">
                    <strong>{completedCount}</strong>
                    <span>Concluídos</span>
                  </div>
                  <div className="summary-stat">
                    <strong>{inProgressCount}</strong>
                    <span>Em andamento</span>
                  </div>
                  <div className="summary-stat">
                    <strong>{milestones.length}</strong>
                    <span>Total de marcos</span>
                  </div>
                </div>

                {selectedPlan.status === "draft" && (
                  <div className="notice" role="alert">
                    <AlertTriangle size={16} aria-hidden="true" />
                    <span>Este plano está em rascunho. Ative-o para começar a acompanhar o progresso.</span>
                  </div>
                )}

                <div className="milestones-section">
                  <div className="section-heading">
                    <h4>Marcos do Plano</h4>
                    <button
                      className="button"
                      onClick={() => setShowAddMilestone(selectedPlan.id)}
                      disabled={busy}
                    >
                      <Plus size={15} aria-hidden="true" />
                      Adicionar marco
                    </button>
                  </div>

                  {showAddMilestone === selectedPlan.id && (
                    <form className="stack milestone-form" onSubmit={(e) => { e.preventDefault(); handleAddMilestone(selectedPlan.id, milestoneForms[selectedPlan.id] || {}); }} aria-labelledby="add-milestone-heading">
                      <h4 id="add-milestone-heading">Novo Marco</h4>
                      <Field label="Título">
                        <input
                          required
                          placeholder="Ex.: Concluir curso de Python para Data Science"
                          value={milestoneForms[selectedPlan.id]?.title || ""}
                          onChange={(e) => setMilestoneForms({ ...milestoneForms, [selectedPlan.id]: { ...milestoneForms[selectedPlan.id], title: e.target.value } })}
                        />
                      </Field>
                      <Field label="Descrição e critério de conclusão">
                        <textarea
                          rows={2}
                          placeholder="O que será feito e como saber que está pronto?"
                          value={milestoneForms[selectedPlan.id]?.completion_criteria || ""}
                          onChange={(e) => setMilestoneForms({ ...milestoneForms, [selectedPlan.id]: { ...milestoneForms[selectedPlan.id], completion_criteria: e.target.value } })}
                        />
                      </Field>
                      <div className="form-grid">
                        <Field label="Ordem">
                          <input
                            type="number"
                            min={0}
                            value={milestoneForms[selectedPlan.id]?.order ?? milestones.length}
                            onChange={(e) => setMilestoneForms({ ...milestoneForms, [selectedPlan.id]: { ...milestoneForms[selectedPlan.id], order: Number(e.target.value) } })}
                          />
                        </Field>
                        <Field label="Semanas estimadas">
                          <input
                            type="number"
                            min={1}
                            max={52}
                            value={milestoneForms[selectedPlan.id]?.estimated_weeks ?? 1}
                            onChange={(e) => setMilestoneForms({ ...milestoneForms, [selectedPlan.id]: { ...milestoneForms[selectedPlan.id], estimated_weeks: Number(e.target.value) } })}
                          />
                        </Field>
                        <Field label="Semana de início (opcional)">
                          <input
                            type="number"
                            min={0}
                            value={milestoneForms[selectedPlan.id]?.start_week ?? ""}
                            onChange={(e) => setMilestoneForms({ ...milestoneForms, [selectedPlan.id]: { ...milestoneForms[selectedPlan.id], start_week: e.target.value ? Number(e.target.value) : null } })}
                          />
                        </Field>
                      </div>
                      <div className="button-row">
                        <button type="submit" className="button primary" disabled={busy}>
                          Adicionar marco
                        </button>
                        <button type="button" className="button" onClick={() => setShowAddMilestone(null)} disabled={busy}>
                          Cancelar
                        </button>
                      </div>
                    </form>
                  )}

                  {milestones.length === 0 && !showAddMilestone && (
                    <div className="milestones-empty" role="status">
                      <Target size={24} aria-hidden="true" />
                      <p>Nenhum marco definido. Adicione marcos para dividir seu plano em etapas concretas.</p>
                    </div>
                  )}

                  <div className="milestones-list" role="list" aria-label="Lista de marcos">
                    {milestones.map((m) => (
                      <div key={m.id} className="milestone-card" role="listitem">
                        <div className="milestone-header">
                          <div className="milestone-title-row">
                            <strong>{m.title}</strong>
                            <StatusIndicator
                              status={getMilestoneStatusType(m.status)}
                              label={getMilestoneStatusLabel(m.status)}
                            />
                          </div>
                          <div className="milestone-meta">
                            <span><Clock size={12} aria-hidden="true" /> {m.estimated_weeks} sem</span>
                            {m.start_week !== null && <span><CalendarDays size={12} aria-hidden="true" /> Início: semana {m.start_week}</span>}
                            {m.target_date && <span><CalendarDays size={12} aria-hidden="true" /> Alvo: {new Date(m.target_date).toLocaleDateString("pt-BR")}</span>}
                          </div>
                        </div>

                        {m.description && <p className="milestone-description">{m.description}</p>}
                        {m.completion_criteria && (
                          <div className="completion-criteria">
                            <CheckCircle2 size={14} aria-hidden="true" />
                            <span>Critério: {m.completion_criteria}</span>
                          </div>
                        )}

                        {m.depends_on.length > 0 && (
                          <div className="dependencies">
                            <VisuallyHidden>Depende de: </VisuallyHidden>
                            <span>Depende de:</span>
                            {m.depends_on.map((depId: string) => {
                              const dep = milestones.find((mm) => mm.id === depId);
                              return <span key={depId} className="dep-tag">{dep?.title || depId}</span>;
                            })}
                          </div>
                        )}

                        {m.resources.length > 0 && (
                          <details className="resources">
                            <summary>Recursos ({m.resources.length})</summary>
                            <ul>
                              {m.resources.map((r: CareerPlanResource, i: number) => (
                                <li key={i}>
                                  <a href={r.url} target="_blank" rel="noreferrer">{r.title}</a>
                                  <span className="resource-meta">
                                    <span>{r.type}</span>
                                    <StatusIndicator
                                      status={r.access_type === "free" ? "success" : r.access_type === "freemium" ? "warning" : "info"}
                                      label={r.access_type}
                                    />
                                    {r.checked_at && <span>Verificado em {new Date(r.checked_at).toLocaleDateString("pt-BR")}</span>}
                                  </span>
                                </li>
                              ))}
                            </ul>
                          </details>
                        )}

                        <div className="milestone-actions">
                          {m.status !== "completed" && (
                            <>
                              <button
                                className="button"
                                onClick={() => handleUpdateMilestone(selectedPlan.id, m.id, { status: "in_progress" })}
                                disabled={busy}
                              >
                                Iniciar
                              </button>
                              <button
                                className="button primary"
                                onClick={() => handleCompleteMilestone(selectedPlan.id, m.id)}
                                disabled={busy}
                              >
                                <CheckCircle2 size={14} aria-hidden="true" />
                                Concluir
                              </button>
                            </>
                          )}
                          {m.status === "completed" && (
                            <button
                              className="button"
                              onClick={() => handleReopenMilestone(selectedPlan.id, m.id)}
                              disabled={busy}
                            >
                              Reabrir
                            </button>
                          )}
                          <button
                            className="icon-button danger"
                            aria-label={`Remover marco: ${m.title}`}
                            onClick={() => handleDeleteMilestone(selectedPlan.id, m.id)}
                            disabled={busy}
                          >
                            <Trash2 size={15} aria-hidden="true" />
                            <VisuallyHidden>Remover {m.title}</VisuallyHidden>
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>

                  {milestones.length > 0 && (
                    <div className="plan-progress" role="img" aria-label={`Progresso: ${completedCount} de ${milestones.length} marcos concluídos`}>
                      <div className="progress-bar">
                        <div className="progress-fill" style={{ width: `${milestones.length > 0 ? (completedCount / milestones.length) * 100 : 0}%` }} />
                      </div>
                      <VisuallyHidden>{completedCount} de {milestones.length} marcos concluídos ({(milestones.length > 0 ? (completedCount / milestones.length) * 100 : 0).toFixed(0)}%)</VisuallyHidden>
                    </div>
                  )}
                </div>
              </>
            ) : (
              <Empty
                title="Selecione ou crie um plano"
                description="Escolha um plano na lista ou crie um novo vinculado a um objetivo de carreira."
              />
            )}
          </section>
        </div>
      )}
    </>
  );
}