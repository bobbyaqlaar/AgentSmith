import Link from "next/link";
import { getDLQStatus } from "@/lib/dlq";
import { appsWith } from "@/lib/authz";
import { currentAccess } from "@/lib/currentAccess";
import { MetricCard } from "@/components/ui/Card";

export const dynamic = "force-dynamic";

export default async function DLQPage() {
  const access = await currentAccess();

  const dlq = await getDLQStatus();
  const visibleTenantIds = appsWith(access, "ops.read", Object.keys(dlq.pendingByTenant));
  const totalPending = visibleTenantIds.reduce((sum, id) => sum + (dlq.pendingByTenant[id] ?? 0), 0);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-medium">Dead-letter queue</h2>
        <p className="text-sm text-black/60 dark:text-white/60 mt-1">
          Failed activities — including recoverable ones a human can fix and replay in place
          (e.g. a tool call that hallucinated a field name) — see{" "}
          <code className="text-black/80 dark:text-white/80">agentsmith/dead_letter.py</code> and{" "}
          <code className="text-black/80 dark:text-white/80">run_with_recoverable_step</code>.
          Click a tenant to view, edit, and replay or discard individual entries.
        </p>
      </div>

      {!dlq.wired ? (
        <p className="text-amber-700 dark:text-amber-400">
          Not wired — no worker has constructed a <code>DeadLetterQueue</code> against this database yet.
          The table is created on first use, not by this portal&apos;s migration (see db/schema.sql).
        </p>
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
            <MetricCard label="Pending entries" value={totalPending} tone={totalPending > 0 ? "warning" : "success"} />
            <MetricCard label="Apps with entries" value={visibleTenantIds.filter((id) => dlq.pendingByTenant[id] > 0).length} />
          </div>

          {visibleTenantIds.length === 0 ? (
            <p className="text-black/60 dark:text-white/60">No DLQ entries for any app you have access to.</p>
          ) : (
            <div className="border border-black/10 dark:border-white/10 rounded-lg overflow-hidden">
              <table className="w-full text-left text-sm">
                <thead className="bg-black/[0.03] dark:bg-white/[0.05] text-black/60 dark:text-white/60">
                  <tr>
                    <th className="py-2.5 px-4 font-medium">App</th>
                    <th className="py-2.5 px-4 font-medium">Pending</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleTenantIds.map((id) => (
                    <tr key={id} className="border-t border-black/10 dark:border-white/10">
                      <td className="py-2.5 px-4">
                        <Link className="text-blue-700 dark:text-blue-400 hover:underline" href={`/ops/dlq/${id}`}>
                          {id}
                        </Link>
                      </td>
                      <td className="py-2.5 px-4">{dlq.pendingByTenant[id] ?? 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
