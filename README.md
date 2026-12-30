<p align="center">
  <img src="custom_components/liveboxtv_ng/brand/logo.png" alt="Livebox TV NG" width="200">
</p>

# Livebox TV NG

Intégration **Home Assistant** pour les décodeurs **TV UHD d'Orange** (France), pilotés par
leur API locale `remoteControl` et leur **MediaRenderer UPnP**. Développée et essayée sur le
modèle **WHD94** (SoftAtHome).

> **In English** — Home Assistant integration for Orange (France) TV UHD set-top boxes: power,
> channels, volume, remote keys and current programme. Everything is set up from the UI, which
> is available in English and French. Channel names and programmes come from Orange France's
> online services.

Projet personnel, sans lien avec Orange. Orange et Livebox sont des marques de leur propriétaire.

## ✨ Fonctionnalités

- 🔌 **Configuration par l'interface** (config flow) — plus de YAML.
- 🔎 **Découverte automatique** des décodeurs sur le réseau (**SSDP** *et* **DHCP**).
- 🧭 **Multi-décodeurs** : gère plusieurs box (salon, chambre…) sans conflit.
- 📡 **Liste des chaînes d'Orange** : noms officiels, dans l'ordre du bouquet, sans liste figée
  dans le code.
- 🎬 **EPG enrichi** : programme en cours (titre, image) sur la chaîne regardée.
- 🔊 **Volume / mute réels** via UPnP `RenderingControl` (MediaRenderer du décodeur).
- ▶️ **État de lecture** du direct (voir [Limites](#️-limites) pour la pause et les applications).
- 🏷️ **Contexte du décodeur** en attribut : direct, accueil, Netflix, Media Center…
- 📺 **Zapping** (sélection de source), **télécommande** (entité `remote`, toutes les touches).
- 💤 **Robuste à la veille / coupure** : si le décodeur est éteint au démarrage de HA,
  l'entité devient simplement `unavailable` (jamais perdue) et revient seule au réveil.
- 🩺 **Diagnostics** téléchargeables, adresses et identifiants masqués.
- 🌐 **IP non réservée gérée** : l'identité repose sur l'adresse MAC ; un changement d'IP
  (DHCP) est suivi automatiquement via SSDP/DHCP.

## 📦 Installation

### Installation via Marketplace (ex-HACS)

1. Ajouter ce dépôt comme **dépôt personnalisé** :

[![Ajouter le dépôt](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=cerealkiller57540&repository=liveboxtv_ng&category=Integration)

2. Installer l'intégration **Livebox TV NG**. Home Assistant 2026.3 ou plus récent est requis.
3. Redémarrer Home Assistant.
4. Configurer l'intégration (généralement le décodeur est déjà **découvert** automatiquement) :

[![Ajouter l'intégration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=liveboxtv_ng)

### Installation manuelle

1. Télécharger les fichiers de l'intégration depuis ce dépôt.
2. Copier le dossier `custom_components/liveboxtv_ng/` dans le répertoire `custom_components/`
   de votre configuration Home Assistant.
3. Redémarrer Home Assistant.
4. Configurer l'intégration :

[![Ajouter l'intégration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=liveboxtv_ng)

## ⚙️ Configuration

- En général, le décodeur est **découvert automatiquement** (SSDP/DHCP) : il apparaît dans
  **Paramètres → Appareils et services**, il suffit de confirmer.
- Sinon : **Ajouter une intégration → Livebox TV NG**, et saisir l'IP du décodeur.
- Pour corriger l'adresse d'un décodeur déjà ajouté : menu **⋮ → Reconfigurer**.

> Prérequis : l'UPnP doit être actif sur la Livebox (Configuration avancée → Réseau → UPnP),
> ce qui est le cas par défaut.

## 🧩 Entités créées (par décodeur)

| Entité | Rôle |
|---|---|
| `media_player.<nom>` | État, chaîne, volume/mute, zapping, EPG en cours |
| `remote.<nom>_telecommande` | Envoi de touches (`send_command`) |

Touches disponibles pour `remote.send_command` : `POWER`, `0`–`9`, `CH+`/`CH-`,
`VOL+`/`VOL-`, `MUTE`, `UP`/`DOWN`/`LEFT`/`RIGHT`/`OK`, `BACK`, `MENU`, `PLAY/PAUSE`,
`FFWD`/`FBWD`, `REC`, `VOD`, `GUIDE`. Une touche ou une chaîne inconnue donne une erreur,
et rien n'est envoyé au décodeur.

### Attributs du `media_player`

| Attribut | Contenu |
|---|---|
| `osd_context` | Ce que le décodeur affiche, valeur brute de l'API |
| `played_media_type` | Type de média, `LIVE` pour une chaîne en direct |
| `epg_id` | Identifiant EPG de la chaîne en cours |

Un attribut sans valeur n'est pas publié.

Valeurs de `osd_context` relevées sur un décodeur TV UHD (liste non exhaustive, la casse compte) :

| Valeur | À l'écran |
|---|---|
| `LIVE` | Chaîne en direct |
| `HOMEPAGE` | Accueil |
| `netflix` | Netflix |
| `RMCPLUS` | Replay ouvert dans l'application RMC |
| `DIGITAL_HOME` | Media Center (fichier lu depuis un serveur DLNA) |
| `MAIN_PROCESS` | Veille |

Exemple, tamiser la lumière à l'ouverture de Netflix :

```yaml
triggers:
  - trigger: state
    entity_id: media_player.decodeur_tv
    attribute: osd_context
    to: "netflix"
actions:
  - action: light.turn_on
    target:
      entity_id: light.salon
    data:
      brightness_pct: 20
```

## ⚠️ Limites

- **Veille prolongée** : un décodeur peut quitter le réseau quelques minutes après sa mise en veille
  (5 minutes relevées sur un WHD94). L'entité passe alors à `unavailable` et Home Assistant ne peut
  plus l'allumer : il faut la télécommande. Un essai de Wake-on-LAN n'a pas réveillé ce décodeur.
- **Pause du direct non détectée** : le décodeur continue d'annoncer `PLAY`, l'entité reste
  donc à `playing`.
- **Applications, replay et Media Center** : le décodeur n'annonce ni lecture, ni pause, ni titre.
  L'entité est à `on` et seul `osd_context` indique ce qui est ouvert.
- **Lecture et pause envoient la même touche** (`PLAY/PAUSE`), qui bascule de l'une à l'autre.
- Le décodeur ne liste pas ses chaînes via l'API locale : la liste vient des services en
  ligne d'Orange France. Sans Internet, la télécommande et le volume continuent de marcher, mais
  la liste des chaînes et le programme en cours peuvent manquer.
- L'API `remoteControl` n'expose pas de réglage de volume fin : le volume/mute « réels »
  passent par l'UPnP, le step volume passe par les touches télécommande.
- **Volume changé à la télécommande** : il apparaît dans Home Assistant au cycle suivant (10 s). Le
  décodeur ne le met à jour qu'après une écriture UPnP ; l'intégration réécrit donc à chaque cycle
  l'état de la sourdine, sans le modifier.

## 🔄 Passer de la 0.1.0 à la 1.0.0

Les décodeurs déjà ajoutés, leurs entités et leurs identifiants sont conservés. À vérifier dans vos
automatisations :

- **Noms de chaînes** : ce sont désormais ceux de l'annuaire d'Orange, et certains changent
  (`C+ FOOT` devient `CANAL+FOOT`, `SYFY` devient `SCIFI`). La casse ne compte pas.
- **Touches** : seuls les noms listés plus haut sont acceptés. Les alias non documentés, comme
  `CHANNEL_UP`, `DPAD_UP` ou `MEDIA_REWIND`, sont retirés.
- **Erreurs** : une commande refusée ou une chaîne inconnue fait échouer l'action, au lieu d'être
  ignorée. Ajoutez `continue_on_error: true` si la suite doit s'exécuter quand même.
- **Pays** : ce réglage est retiré, seule la France est prise en charge.

## 📝 Licence

MIT — voir [LICENSE](LICENSE).

## 🙏 Crédits

[AkA57/liveboxtvuhd](https://github.com/AkA57/liveboxtvuhd) a ouvert la voie, et existe toujours :
c'est une autre intégration pour les mêmes décodeurs. Détails dans
[CREDITS](custom_components/liveboxtv_ng/CREDITS.md).
