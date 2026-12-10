# TU1 : tunnels à thème contre l'ennui

- PR : à venir ; demande du propriétaire du 10/12 (« des textures sympa dans les tunnels pour éviter l'ennui », pas
  forcément réalistes, priorité au fun, changements visuels seulement) ; version : 6.0.1 ou suivante
- CHANGELOG (section « Ajouté ») :
  - Les tunnels ne sont plus des tubes gris : chacun prend un thème fantaisie, néon années 80, aquarium avec poissons
    et bulles, hyperespace aux étoiles qui filent ou grotte de cristaux qui brillent. Le thème d'un tunnel change
    chaque jour ; l'entrée s'entoure d'un cadre lumineux à la couleur du thème.
- SUIVI :
  - [ ] TU1 tunnels à thème : `shaders/tunnel_theme.gdshader` (quatre thèmes calculés, sans image), partie `inner`
    de `tunnel_mesh.gd` (UV le long du tube et du profil, thème et graine par tunnel, plus de lampes jaunes),
    sorte de nœud `tunnel_inner` préchauffée (`osm_streamer.gd`, détail selon le préréglage), test de rendu
    `tests/render/test_tunnel_theme_render.gd` (captures : `OPENRIDE_TUNNEL_CAPTURES=<dossier>`) ; banc PC
    3 qualités à passer.
