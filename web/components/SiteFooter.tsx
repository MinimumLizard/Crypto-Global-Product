import Link from "next/link";
import { getTranslations } from "next-intl/server";

import Disclaimer, { SITE_WIDE_DISCLAIMERS } from "./Disclaimer";
import Logo from "./Logo";
import { assetBySlug } from "@/lib/crypto-display";

export default async function SiteFooter() {
  const t = await getTranslations();
  return (
    <footer className="site">
      <div className="container">
        <div className="cols">
          <div>
            <p className="brand-line">
              <Logo size={20} /> {t("site.name")}
            </p>
            <p>{t("footer.tagline")}</p>
          </div>
          <div>
            <h3>{t("footer.markets")}</h3>
            <ul>
              <li><Link href="/crypto">{t("nav.crypto")}</Link></li>
              <li><Link href="/crypto/btc">{assetBySlug("btc")!.name}</Link></li>
              <li><Link href="/crypto/eth">{assetBySlug("eth")!.name}</Link></li>
            </ul>
          </div>
          <div>
            <h3>{t("footer.company")}</h3>
            <ul>
              <li><Link href="/learn">{t("nav.learn")}</Link></li>
              <li><Link href="/plans">{t("nav.plans")}</Link></li>
              <li><Link href="/methods">{t("nav.methods")}</Link></li>
              <li><Link href="/about">{t("nav.about")}</Link></li>
              <li><Link href="/email/crypto">{t("nav.weekly")}</Link></li>
              <li><Link href="/feedback">{t("nav.feedback")}</Link></li>
            </ul>
          </div>
        </div>
        <form className="vote" method="post" action="/api/feedback">
          <input type="hidden" name="kind" value="page_vote" />
          <span>{t("feedback.vote.question")}</span>
          <button type="submit" name="useful" value="yes">{t("feedback.vote.yes")}</button>
          <button type="submit" name="useful" value="no">{t("feedback.vote.no")}</button>
          <Link href="/feedback">{t("feedback.vote.more")}</Link>
        </form>
        <Disclaimer keys={SITE_WIDE_DISCLAIMERS} />
        <p style={{ marginTop: 12 }}>{t("footer.rights")}</p>
      </div>
    </footer>
  );
}
