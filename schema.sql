-- Schéma de la base de données de la veille juridique (Supabase, PostgreSQL).
-- À exécuter une fois dans l'éditeur SQL de Supabase.

-- Où la lecture IMAP s'est arrêtée, une ligne par boîte.
create table etat_lecture (
    adresse        text primary key,
    uidvalidity    bigint not null,
    dernier_uid    bigint not null,
    mis_a_jour_le  timestamptz not null default now()
);

-- Nouveautés extraites des alertes : métadonnées et lien seulement.
create table nouveautes (
    id               bigint generated always as identity primary key,
    base_de_donnees  text not null,
    titre            text not null,
    lien             text not null unique,
    date_courriel    timestamptz not null,
    uid_courriel     bigint not null,
    recue_le         timestamptz not null default now(),
    -- Métadonnées factuelles de l'alerte : section, genre, domaine, date.
    contexte         text,
    -- Auteur de l'alerte, quand le courriel le donne.
    auteur           text
);

-- Un utilisateur par flux. Le jeton secret fait partie de l'URL du flux.
create table utilisateurs (
    id                     bigint generated always as identity primary key,
    nom                    text not null,
    jeton                  text not null unique,
    toutes_les_nouveautes  boolean not null default false
);

-- Mots clés de chaque utilisateur.
create table mots_cles (
    id              bigint generated always as identity primary key,
    utilisateur_id  bigint not null references utilisateurs (id) on delete cascade,
    mot_cle         text not null,
    unique (utilisateur_id, mot_cle)
);

-- Sécurité au niveau des lignes : sans politique, aucun accès public.
-- Seule la clé de service (service_role), qui contourne ces règles, y accède.
alter table etat_lecture enable row level security;
alter table nouveautes   enable row level security;
alter table utilisateurs enable row level security;
alter table mots_cles    enable row level security;

grant select, insert, update, delete
    on etat_lecture, nouveautes, utilisateurs, mots_cles
    to service_role;
