"use client";
import Link from "next/link";
import { ArrowUpRight, MapPin, Star } from "lucide-react";
import { Job, MODES, PRIORITIES, STATES } from "@/lib/types";
import { api, date, post } from "@/lib/api";
import { Score, StatusIndicator, VisuallyHidden } from "./ui";
export function JobCard({
  job,
  onUpdate,
}: {
  job: Job;
  onUpdate?: () => void;
}) {
  const getStatusType = (status: string) => {
    const completed = ["hired", "offer", "rejected", "withdrawn", "no_response"];
    const running = ["recruiter", "screening", "hr_interview", "technical", "case", "final"];
    if (completed.includes(status)) return "success";
    if (running.includes(status)) return "running";
    return "pending";
  };

  const getPriorityStatus = (classification: string) => {
    switch (classification) {
      case "high":
        return "success";
      case "worth":
        return "info";
      case "review":
        return "warning";
      case "low":
        return "error";
      default:
        return "info";
    }
  };

  return (
    <article className="job-card">
      <div className="job-card-top">
        <span className="company-logo" aria-hidden="true">
          {job.company.slice(0, 2).toUpperCase()}
        </span>
        <div>
          <b>{job.company}</b>
          <small>{date(job.created_at)}</small>
        </div>
        <button
          className={`icon-button favorite ${job.favorite ? "selected" : ""}`}
          aria-label={job.favorite ? "Remover dos favoritos" : "Salvar nos favoritos"}
          aria-pressed={job.favorite}
          onClick={async () => {
            try {
              await post(`/jobs/${job.id}/favorite`);
              onUpdate?.();
            } catch (e) {
              alert((e as Error).message);
            }
          }}
        >
          <Star size={17} fill={job.favorite ? "currentColor" : "none"} aria-hidden="true" />
          <VisuallyHidden>{job.favorite ? "Removido dos favoritos" : "Adicionado aos favoritos"}</VisuallyHidden>
        </button>
      </div>
      <Link href={`/jobs/${job.id}`} className="job-title">
        {job.title}
        <ArrowUpRight size={18} aria-hidden="true" />
      </Link>
      <div className="job-location">
        <MapPin size={14} aria-hidden="true" />
        {job.location || "Local não informado"}
        <span>·</span>
        {MODES[job.work_model]}
      </div>
      <div className="job-card-bottom">
        <StatusIndicator
          status={getStatusType(job.application.status)}
          label={STATES[job.application.status]}
        />
        <div className="match-inline">
          <small>Opportunity Score</small>
          <Score small value={job.score} />
        </div>
      </div>
      {job.classification && (
        <div className="job-context">
          <StatusIndicator
            status={getPriorityStatus(job.classification)}
            label={PRIORITIES[job.classification]}
          />
          <small>Cobertura: {job.coverage}%</small>
        </div>
      )}
      <div className="button-row">
        <button
          className="text-button"
          onClick={async () => {
            try {
              await api(`/jobs/${job.id}/archive`, {
                method: "PATCH",
                body: JSON.stringify({ archived: !job.archived_at }),
              });
              onUpdate?.();
            } catch (e) {
              alert((e as Error).message);
            }
          }}
        >
          {job.archived_at ? "Restaurar vaga" : "Arquivar vaga"}
        </button>
        {job.archived_at && (
          <button
            className="text-button"
            onClick={async () => {
              if (
                !confirm(
                  "Excluir permanentemente esta vaga, candidatura e todo o histórico? Esta ação não pode ser desfeita.",
                )
              )
                return;
              try {
                await api(`/jobs/${job.id}?confirm=${job.id}`, {
                  method: "DELETE",
                });
                onUpdate?.();
              } catch (e) {
                alert((e as Error).message);
              }
            }}
          >
            Excluir permanentemente
          </button>
        )}
      </div>
    </article>
  );
}
