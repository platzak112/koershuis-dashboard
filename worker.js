// Cloudflare Worker: start op verzoek van de "Vernieuwen"-knop een nieuwe
// meting (de GitHub Action die update.py draait), zonder dat je GitHub-token
// ooit zichtbaar wordt in de browser.
//
// Zet hieronder bij "owner"/"repo" je eigen gegevens (staan al goed ingevuld
// voor koershuis-dashboard). Je hoeft verder niets in dit bestand aan te
// passen.

const OWNER = "platzak112";
const REPO = "koershuis-dashboard";
const WORKFLOW = "update.yml";
const TOEGESTANE_HERKOMST = "https://platzak112.github.io";

export default {
  async fetch(request, env) {
    const cors = {
      "Access-Control-Allow-Origin": TOEGESTANE_HERKOMST,
      "Access-Control-Allow-Methods": "POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
    };

    if (request.method === "OPTIONS") {
      return new Response(null, { headers: cors });
    }
    if (request.method !== "POST") {
      return new Response(JSON.stringify({ ok: false, reden: "alleen POST toegestaan" }), {
        status: 405,
        headers: { ...cors, "Content-Type": "application/json" },
      });
    }

    const resp = await fetch(
      `https://api.github.com/repos/${OWNER}/${REPO}/actions/workflows/${WORKFLOW}/dispatches`,
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${env.GITHUB_TOKEN}`,
          Accept: "application/vnd.github+json",
          "User-Agent": "koershuis-dashboard-worker",
          "X-GitHub-Api-Version": "2022-11-28",
        },
        body: JSON.stringify({ ref: "main" }),
      }
    );

    if (resp.status === 204) {
      return new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { ...cors, "Content-Type": "application/json" },
      });
    }

    const detail = await resp.text();
    return new Response(JSON.stringify({ ok: false, status: resp.status, detail }), {
      status: 502,
      headers: { ...cors, "Content-Type": "application/json" },
    });
  },
};
