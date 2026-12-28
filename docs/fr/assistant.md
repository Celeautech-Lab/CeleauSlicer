<!-- words: claude chatgpt gemini ia discussion téléphone connecteur -->
[Documentation](index.md) › Plugins et IA

# Imprimer en discutant avec une IA

Dites ce qu'il vous faut : l'IA prépare le plateau, et lance l'impression quand vous dites oui. Éteint par défaut.

> **Testé en partie.** Essayé avec Claude pour ordinateur sur Windows, de la demande au G-code. Le lancement d'une impression : seulement sur des imprimantes simulées. ChatGPT et Gemini : pas essayés.

Réglages → **Imprimer en discutant avec une IA** → activez, choisissez ce que l'IA a le droit de faire, puis **Connecter une IA…**. La fenêtre donne chaque commande avec vos propres chemins. Cette page explique ce qui se passe.

## 1. Sur le même ordinateur (le plus simple)

L'application de l'IA démarre `CeleauSlicer mcp`, un petit pont qui parle à la fenêtre ouverte. Rien ne passe par le réseau. Si CeleauSlicer est fermé, la première demande l'ouvre.

| Application | Comment |
| --- | --- |
| Claude pour ordinateur | **Créer l'extension…** écrit un fichier `.mcpb`. Ouvrez-le avec Claude (Réglages → Extensions → Réglages avancés → Installer une extension). |
| Claude Code | `claude mcp add --scope user celeauslicer -- CHEMIN/CeleauSlicer mcp` |
| ChatGPT pour ordinateur, Codex | Réglages → Serveurs MCP → Ajouter un serveur → STDIO, commande `CHEMIN/CeleauSlicer`, argument `mcp`. Ou `codex mcp add celeauslicer -- CHEMIN/CeleauSlicer mcp` |
| Antigravity | `~/.gemini/config/mcp_config.json` : `{"mcpServers": {"celeauslicer": {"command": "CHEMIN/CeleauSlicer", "args": ["mcp"]}}}` |
| Gemini CLI | `gemini mcp add -s user celeauslicer CHEMIN/CeleauSlicer mcp` |

Ensuite : « Je veux imprimer un crochet pour mon vélo. »

**Mettre à jour ou supprimer CeleauSlicer.** Windows refuse de supprimer un programme qui tourne.

- **Avec l'extension de Claude pour ordinateur :** elle ne démarre CeleauSlicer que le temps d'une demande et le relâche 10 secondes après la dernière. Fermez la fenêtre, puis remplacez le dossier. S'il reste au même endroit, l'extension continue de marcher.
- **Une extension créée avant le 27 décembre 2026 au soir** le garde ouvert tant que Claude tourne : retirez-la dans Réglages → Extensions, puis créez la nouvelle.
- **Les autres applications (Claude Code, ChatGPT, Codex, Antigravity, Gemini CLI)** le gardent ouvert aussi : quittez-les avant de remplacer le dossier.

## 2. Depuis le web ou un téléphone, avec Tailscale

Claude, ChatGPT et Gemini sur le web tournent sur des serveurs loin de chez vous. Ils ne voient pas votre ordinateur, même à travers votre réseau Tailscale, parce qu'ils n'en font pas partie. Tailscale a deux commandes, et la différence compte :

| | `tailscale serve` | `tailscale funnel` |
| --- | --- | --- |
| Qui peut entrer | vos appareils, dans votre réseau Tailscale | n'importe qui sur Internet, en https |
| Pour | ChatGPT pour ordinateur ou Claude Code sur *un autre* de vos ordinateurs | Claude, ChatGPT et Gemini sur le web et sur téléphone |
| Ce qui vous protège | votre réseau Tailscale, et l'autorisation de CeleauSlicer | l'autorisation de CeleauSlicer seule |

**Étapes**

1. Installez [Tailscale](https://tailscale.com/download) sur l'ordinateur de CeleauSlicer et connectez-vous.
2. Dans un terminal : `tailscale funnel --bg 17615`. La première fois, il donne un lien pour autoriser Funnel et les certificats https. Il affiche ensuite une adresse comme `https://mon-ordinateur.mon-reseau.ts.net`.
3. Dans CeleauSlicer, **Connecter une IA… → Sur le web ou un téléphone**, collez cette adresse et enregistrez.
4. Dans votre IA, sur le web, ajoutez le connecteur avec l'adresse que CeleauSlicer affiche (elle finit par `/mcp`) :
   - Claude : Réglages → Connecteurs → Ajouter un connecteur personnalisé ;
   - ChatGPT : Plugins → ajouter un serveur MCP personnalisé ;
   - Gemini : Réglages → Applications connectées → Ajouter une application personnalisée.
5. Une page de votre ordinateur s'ouvre. Dans CeleauSlicer, cliquez **Afficher un code** et tapez-le sur cette page. Vérifiez le nom affiché : `claude.ai`, `chatgpt.com`…
6. Dans l'application de l'IA sur votre téléphone, le connecteur est maintenant là.

**Bon à savoir**

- L'ordinateur doit être allumé, éveillé, et CeleauSlicer ouvert. `--bg` garde le tunnel après un redémarrage.
- Pour refermer la porte : `tailscale funnel reset`. Cela ferme tout ce que Funnel publie sur cet ordinateur. Pour retirer une seule IA : **Retirer** dans les réglages.
- Funnel rend public le nom de votre ordinateur : les certificats https sont inscrits dans des registres publics. Renommez d'abord l'ordinateur dans Tailscale si son nom en dit trop.
- Funnel n'ouvre que les ports 443, 8443 et 10000. Gardez 443 : une IA peut refuser les autres. Si 443 sert déjà à autre chose sur cet ordinateur, publiez CeleauSlicer depuis un autre appareil, ou utilisez le tunnel de ChatGPT ci-dessous.
- Pour vos appareils seulement : `tailscale serve --bg 17615`, même adresse, même autorisation. Aucun accès public.
- Avec ChatGPT, OpenAI a aussi son propre tunnel pour les serveurs privés, [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels). Il démarre la même commande, `CeleauSlicer mcp`.

**Ce que chaque service permet (décembre 2026, ça change souvent)**

- **Claude :** connecteurs personnalisés sur le web, puis sur le téléphone.
- **ChatGPT :** demande un abonnement payant, et sur certains il ne peut que lire, donc ni préparer ni lancer. Les pages d'OpenAI se contredisent : essayez. ChatGPT pour ordinateur n'a pas cette limite pour un serveur local.
- **Gemini :** officiellement, adultes avec un compte personnel aux États-Unis ; ailleurs, cela dépend du compte.

## 3. Sans aucune connexion

**Fichier de contexte…** écrit [un fichier](../CeleauSlicer-context.md) qui explique CeleauSlicer à une IA, avec votre imprimante et vos filaments (ni adresse, ni clé). Joignez-le à une discussion avec n'importe quelle IA, ou utilisez **Copier le contexte**. L'IA pose ses questions, puis écrit une *commande* :

```json
{"celeau_order": 1, "parts": [{"model": "crochet.stl", "use": "strong", "copies": 2}], "filament": "Generic PETG"}
```

Copiez-la, ouvrez la page Préparer, faites `Ctrl+V`. Les pièces sont placées et tranchées, vous regardez le résultat et vous lancez l'impression vous-même.

## Ce que l'IA peut faire avec l'imprimante

| Choix | Lancement d'une impression |
| --- | --- |
| Préparer seulement | Le fichier attend sur la page Imprimante. |
| Lancer si j'accepte ici (par défaut) | Vous dites oui dans la discussion, puis dans une fenêtre sur l'ordinateur. |
| Lancer depuis la discussion | Votre oui dans la discussion suffit. La première impression de chaque imprimante demande encore sur l'ordinateur. |

Quel que soit le choix : l'IA doit dire que vous avez confirmé le plateau vide et le filament, un plateau modifié depuis n'est pas lancé, et rien ne part par-dessus une impression en cours. Un oui donné depuis un canapé vaut ce que vaut votre souvenir du plateau : une pièce restée dessus peut casser la machine. Ne laissez pas une impression sans surveillance.

**Pas encore essayé sur une vraie imprimante.** L'extension de Claude pour ordinateur a été essayée sur Windows jusqu'au plateau tranché et à son G-code ; le lancement et le suivi d'une impression, seulement sur des imprimantes simulées. Faites les premières impressions à côté de la machine.
