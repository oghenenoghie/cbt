"use client";

import { createPortal } from "react-dom";

import { formatDateTime } from "@/lib/format";
import { useSignedIn } from "@/lib/session";
import type { Exam, ExamResults, StudentResult } from "@/lib/types";

const REMARK: Record<StudentResult["status"], string> = {
  not_sat: "Didn't sit",
  in_progress: "Sitting now",
  submitted: "",
};

const percent = (value: number) => `${Math.round(value)}%`;

/**
 * The score sheet for the students listed on screen, in the same order. It is only visible in
 * print, where the print stylesheet hides the rest of the page (globals.css, `.print-sheet`).
 */
export function ScoreSheet({
  exam,
  results,
  students,
  subject,
  term,
  classes,
}: {
  exam: Exam;
  results: ExamResults;
  students: StudentResult[];
  subject: string;
  term: string;
  classes: string;
}) {
  const { school } = useSignedIn();
  const percentages = students.map((s) => s.percentage).filter((p): p is number => p !== null);
  const toMark = students.reduce((total, s) => total + s.pending_marking, 0);
  const sitting = students.some((s) => s.status === "in_progress");

  return createPortal(
    <div className="print-sheet" aria-hidden="true">
      <header className="print-sheet-head">
        {school.logo_url && (
          // The school's logo, served by the API at a small fixed size.
          // eslint-disable-next-line @next/next/no-img-element
          <img src={school.logo_url} alt="" />
        )}
        <div>
          <p className="print-sheet-school">{school.name}</p>
          <p className="print-sheet-title">Score sheet: {exam.title}</p>
          <p>
            {subject} · {classes} · {term}
          </p>
          <p>
            Exam opened {formatDateTime(exam.opens_at)} · Marked out of {results.max_score}
          </p>
        </div>
      </header>
      {(toMark > 0 || sitting) && (
        <p className="print-sheet-warning">
          Provisional:{" "}
          {[
            toMark > 0 && `${toMark} written ${toMark === 1 ? "answer is" : "answers are"} still to be marked and count as 0`,
            sitting && "some students are still sitting",
          ]
            .filter(Boolean)
            .join("; ")}
          .
        </p>
      )}
      <table>
        <thead>
          <tr>
            <th scope="col">No.</th>
            <th scope="col">Student</th>
            <th scope="col">Class</th>
            <th scope="col" className="num">
              Score
            </th>
            <th scope="col" className="num">
              %
            </th>
            <th scope="col">Remark</th>
          </tr>
        </thead>
        <tbody>
          {students.map((s, index) => (
            <tr key={s.candidate_id}>
              <td>{index + 1}</td>
              <td>{s.candidate_name}</td>
              <td>{s.arm_name ?? "No longer in the class"}</td>
              <td className="num">{s.score ?? "–"}</td>
              <td className="num">{s.percentage === null ? "–" : percent(s.percentage)}</td>
              <td>{s.pending_marking > 0 ? `${s.pending_marking} to mark` : REMARK[s.status]}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <footer className="print-sheet-foot">
        <p>
          Students: {students.length} · With a score: {percentages.length} · Without a score:{" "}
          {students.length - percentages.length}
          {percentages.length > 0 && (
            <>
              {" "}
              · Average: {percent(percentages.reduce((a, b) => a + b, 0) / percentages.length)} · Highest:{" "}
              {percent(Math.max(...percentages))} · Lowest: {percent(Math.min(...percentages))}
            </>
          )}
        </p>
        <div className="print-sheet-signatures">
          <span>Teacher&apos;s signature and date</span>
          <span>Head&apos;s signature and date</span>
        </div>
      </footer>
    </div>,
    document.body,
  );
}
