// Production du flux Atom d'un utilisateur.
//
// Adresse : /functions/v1/flux?jeton=<jeton de l'utilisateur>
// Le flux contient seulement des métadonnées et des liens :
// titre, lien, date et base de données de chaque nouveauté.

// Période couverte par le flux, en jours.
const JOURS = 30;

const SUPABASE_URL = Deno.env.get("SUPABASE_URL")!;
// Clé secrète fournie par Supabase à chaque fonction Edge.
const CLE_SECRETE = JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS")!)["default"];

type Utilisateur = { id: number; nom: string; toutes_les_nouveautes: boolean };
type Nouveaute = {
  base_de_donnees: string;
  titre: string;
  lien: string;
  date_courriel: string;
};

// Lit une table par l'API REST de Supabase.
async function lire<T>(chemin: string): Promise<T[]> {
  const reponse = await fetch(`${SUPABASE_URL}/rest/v1/${chemin}`, {
    headers: { apikey: CLE_SECRETE },
  });
  if (!reponse.ok) {
    throw new Error(`Supabase a répondu ${reponse.status}`);
  }
  return await reponse.json();
}

// Remplace les caractères réservés du XML.
function echapper(texte: string): string {
  return texte
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function produireAtom(utilisateur: Utilisateur, nouveautes: Nouveaute[], adresse: string): string {
  const misAJour = nouveautes[0]?.date_courriel ?? new Date().toISOString();
  const entrees = nouveautes.map((nouveaute) => `
  <entry>
    <title>${echapper(nouveaute.titre)}</title>
    <link href="${echapper(nouveaute.lien)}"/>
    <id>${echapper(nouveaute.lien)}</id>
    <updated>${nouveaute.date_courriel}</updated>
    <category term="${echapper(nouveaute.base_de_donnees)}"/>
  </entry>`).join("");

  return `<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Veille juridique : ${echapper(utilisateur.nom)}</title>
  <id>urn:veille-juridique:utilisateur:${utilisateur.id}</id>
  <link rel="self" href="${echapper(adresse)}"/>
  <updated>${misAJour}</updated>
  <author><name>Veille juridique</name></author>${entrees}
</feed>
`;
}

Deno.serve(async (requete: Request) => {
  const jeton = new URL(requete.url).searchParams.get("jeton");
  if (!jeton) {
    return new Response("Flux introuvable", { status: 404 });
  }

  const [utilisateur] = await lire<Utilisateur>(
    `utilisateurs?jeton=eq.${encodeURIComponent(jeton)}&select=id,nom,toutes_les_nouveautes`,
  );
  if (!utilisateur) {
    return new Response("Flux introuvable", { status: 404 });
  }

  const depuis = new Date(Date.now() - JOURS * 24 * 60 * 60 * 1000).toISOString();
  const nouveautes = await lire<Nouveaute>(
    `nouveautes?recue_le=gte.${encodeURIComponent(depuis)}` +
      "&select=base_de_donnees,titre,lien,date_courriel&order=date_courriel.desc",
  );

  let retenues = nouveautes;
  if (!utilisateur.toutes_les_nouveautes) {
    const motsCles = await lire<{ mot_cle: string }>(
      `mots_cles?utilisateur_id=eq.${utilisateur.id}&select=mot_cle`,
    );
    const mots = motsCles.map((ligne) => ligne.mot_cle.toLocaleLowerCase("fr"));
    retenues = nouveautes.filter((nouveaute) => {
      const titre = nouveaute.titre.toLocaleLowerCase("fr");
      return mots.some((mot) => titre.includes(mot));
    });
  }

  return new Response(produireAtom(utilisateur, retenues, requete.url), {
    headers: { "Content-Type": "application/atom+xml; charset=utf-8" },
  });
});
