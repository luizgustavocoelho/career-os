"use client";
import { useState } from "react";
import { Target } from "lucide-react";
import { Gap } from "@/lib/types";
import {
  Empty,
  ErrorBox,
  Heading,
  Loading,
  useLoad,
  StatusIndicator,
  VisuallyHidden,
} from "@/components/ui";
export default function Gaps() {
  const { data, error } = useLoad<Gap>("/gaps");
  const [filter, setFilter] = useState("all");

  const getCategoryLabel = (category: string) => {
    switch (category) {
      case "strong":
        return "Declarada forte";
      case "weak":
        return "Em desenvolvimento";
      case "missing":
        return "Não registrada";
      default:
        return category;
    }
  };

  const getCategoryStatus = (category: string) => {
    switch (category) {
      case "strong":
        return "success";
      case "weak":
        return "warning";
      case "missing":
        return "error";
      default:
        return "info";
    }
  };

  return (
    <>
      <Heading
        eyebrow="APRENDA COM DIREÇÃO"
        title="Career Gap"
        description="O que suas oportunidades pedem — e onde seu próximo aprendizado pode fazer diferença."
      />
      <ErrorBox message={error} />
      {!data ? (
        <Loading />
      ) : (
        <>
          <div className="insight-banner">
            <Target size={25} aria-hidden="true" />
            <div>
              <b>Baseado em {data.sample_size} vaga(s) do seu radar.</b>
              <p>{data.scope}</p>
            </div>
          </div>
          <div className="tabs" role="tablist" aria-label="Filtrar habilidades">
            {[
              ["all", "Todas as skills"],
              ["missing", "Não registradas"],
              ["weak", "Em desenvolvimento"],
              ["strong", "Declaradas fortes"],
              ["impact", "Alto impacto"],
            ].map(([k, v]) => (
              <button
                key={k}
                role="tab"
                aria-selected={filter === k}
                className={filter === k ? "active" : ""}
                onClick={() => setFilter(k)}
              >
                {v}
              </button>
            ))}
          </div>
          <section className="panel" aria-labelledby="gaps-heading">
            <h2 id="gaps-heading" className="sr-only">
              Tabela de lacunas de carreira
            </h2>
            {data.skills.length ? (
              <>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th scope="col">Habilidade</th>
                        <th scope="col">Frequência na amostra</th>
                        <th scope="col">Seu perfil</th>
                        <th scope="col">Prioridade de estudo</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.skills
                        .filter(
                          (s) =>
                            filter === "all" ||
                            (filter === "impact" && s.high_impact) ||
                            s.category === filter,
                        )
                        .map((s) => (
                          <tr key={s.skill}>
                            <td>
                              <b>{s.skill}</b>
                              <small>
                                {s.mandatory_count} requisito(s) obrigatório(s)
                              </small>
                            </td>
                            <td>
                              <div className="frequency">
                                <div className="bar-track" role="img" aria-label={`${s.percentage}% de frequência`}>
                                  <span style={{ width: `${s.percentage}%` }} />
                                </div>
                                <b>{s.percentage}%</b>
                              </div>
                              <small>
                                {s.count} de {data.sample_size} vagas
                              </small>
                            </td>
                            <td>
                              <StatusIndicator
                                status={getCategoryStatus(s.category)}
                                label={getCategoryLabel(s.category)}
                              />
                            </td>
                            <td>
                              {s.high_impact ? (
                                <>
                                  <StatusIndicator
                                    status="info"
                                    label="Alto impacto na amostra"
                                  />
                                  <VisuallyHidden>
                                    Alto impacto: habilidade ausente ou fraca em pelo menos 30% da amostra
                                  </VisuallyHidden>
                                </>
                              ) : (
                                <VisuallyHidden>Impacto normal</VisuallyHidden>
                              )}
                            </td>
                          </tr>
                        ))}
                    </tbody>
                  </table>
                </div>
                <p className="muted">
                  <strong>Alto impacto:</strong> habilidade ausente ou fraca em
                  pelo menos 30% da amostra. Isso mede frequência, não garante
                  aumento de score nem contratação. Nível declarado não substitui
                  evidências.
                </p>
              </>
            ) : (
              <Empty
                title="Seu mapa de aprendizado se forma com dados"
                description="Analise vagas reais e mantenha seu perfil atualizado para identificar gaps relevantes."
                href="/radar"
                action="Ir para o radar"
              />
            )}
          </section>
        </>
      )}
    </>
  );
}
