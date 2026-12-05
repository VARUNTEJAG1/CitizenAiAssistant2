import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../services/api";
import { useI18n } from "../../context/I18nContext";
import { useLoad } from "../../components/useLoad";
import { Card, EmptyState, ErrorNote, Spinner, inputCls } from "../../components/ui";

export default function Services() {
  const { t, lang } = useI18n();
  const [q, setQ] = useState("");
  const { data, error, loading, reload } = useLoad(() => api.services({ q }), [q]);
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{t("services")}</h1>
      <input className={`${inputCls} max-w-md`} value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("searchServices")} aria-label={t("searchServices")} />
      {loading && <Spinner />}
      <ErrorNote error={error} onRetry={reload} />
      {data && data.length === 0 && <EmptyState>{t("nothingHere")}</EmptyState>}
      <div className="grid md:grid-cols-2 gap-4">
        {data?.map((s) => (
          <Card key={s.id}>
            <h2 className="font-semibold text-lg">{lang === "te" ? s.name_te : s.name_en}</h2>
            <p className="text-sm text-ink/70">{t("department")}: {s.department}</p>
            <p className="my-2">{lang === "te" ? s.description_te : s.description_en}</p>
            <p className="text-sm mb-3">{t("fee")}: {Number(s.fee_amount) > 0 ? `${s.fee_amount} ${s.fee_currency}` : t("free")}</p>
            <Link to={`/apply/${s.code}`} className="inline-flex items-center min-h-11 px-4 rounded-md bg-river text-white font-semibold hover:bg-river-dark">{t("startApplication")}</Link>
          </Card>
        ))}
      </div>
    </div>
  );
}
