# Crédits et sources

## Projets qui ont précédé celui-ci

- **[AkA57/liveboxtvuhd](https://github.com/AkA57/liveboxtvuhd)** : intégration Home Assistant pour
  les mêmes décodeurs. Elle a fait connaître l'API locale `remoteControl` et la grille d'Orange.
  Les versions de Livebox TV NG antérieures à la 1.0.0 en reprenaient les codes de touches et la
  table des chaînes. Ces parties ont été réécrites à partir des sources ci-dessous.
- **[Rapace29/DecodeurTVUHD](https://github.com/Rapace29/DecodeurTVUHD)** : pilotage du décodeur TV UHD.
- **[codding-nepale](https://github.com/codding-nepale)** : attributs `osd_context`,
  `played_media_type` et `epg_id`.

## D'où viennent les données

| Élément | Source |
|---|---|
| Codes de touches | noyau Linux, `include/uapi/linux/input-event-codes.h` |
| Noms et numéros des chaînes | annuaire en ligne d'Orange, lu à l'exécution |
| Programmes | grille en ligne d'Orange, lue à l'exécution |
| Volume, sourdine, transport | description UPnP publiée par le décodeur |
| États du décodeur | réponses relevées sur un WHD94 |

Le « TV » du logo utilise la police Permanent Marker (Apache 2.0). Le logo Orange appartient à Orange.

## À ne pas confondre

**[Cyr-ius/hass-livebox-component](https://github.com/Cyr-ius/hass-livebox-component)** concerne la
Livebox elle-même (réseau, Wi-Fi), pas le décodeur TV.
