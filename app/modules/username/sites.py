"""Lista curada de plataformas para Username Intelligence.

Cada entrada declara cómo se comprueba el perfil. `soft=True` significa que el
sitio tiene muro de login o es una SPA que devuelve 200 incluso sin cuenta: en
ese caso el resultado es "incierto" salvo que un marcador de no encontrado sea
concluyente. Nunca se usa un 200 aislado como prueba de existencia.
"""

from __future__ import annotations

SITES = [
    {"name": "GitHub", "url": "https://github.com/{u}", "category": "código", "method": "API pública GitHub", "not_found": [], "found": ["vcard-details"], "soft": False, "api": "github"},
    {"name": "LinkedIn", "url": "https://www.linkedin.com/in/{u}/", "category": "profesional", "method": "perfil público / anti-bot", "not_found": ["page not found", "this page doesn't exist"], "soft": True, "note": "LinkedIn suele bloquear la verificación automática; abrí el perfil y confirmá manualmente."},
    {"name": "GitLab", "url": "https://gitlab.com/{u}", "category": "código", "method": "API pública GitLab", "not_found": [], "soft": False, "api": "gitlab"},
    {"name": "Codeforces", "url": "https://codeforces.com/profile/{u}", "category": "código", "method": "API pública Codeforces", "not_found": [], "soft": False, "api": "codeforces"},
    {"name": "Bitbucket", "url": "https://bitbucket.org/{u}/", "category": "código", "method": "HTTP 404", "not_found": [], "soft": False},
    {"name": "Codeberg", "url": "https://codeberg.org/{u}", "category": "código", "method": "API pública Codeberg", "not_found": [], "soft": False, "api": "codeberg"},
    {"name": "Docker Hub", "url": "https://hub.docker.com/u/{u}", "category": "código", "method": "API pública Docker Hub", "not_found": [], "soft": False, "api": "docker"},
    {"name": "npm", "url": "https://www.npmjs.com/~{u}", "category": "código", "method": "HTTP 404", "not_found": [], "soft": False},
    {"name": "PyPI", "url": "https://pypi.org/user/{u}/", "category": "código", "method": "marcador de perfil", "not_found": [], "found": ["profile of"], "soft": False},
    {"name": "Hugging Face", "url": "https://huggingface.co/{u}", "category": "IA", "method": "API pública Hugging Face", "not_found": [], "soft": False, "api": "huggingface"},
    {"name": "Kaggle", "url": "https://www.kaggle.com/{u}", "category": "datos", "method": "marcador + SPA", "not_found": ["page not found", "404"], "soft": True},
    {"name": "Replit", "url": "https://replit.com/@{u}", "category": "código", "method": "marcador + SPA", "not_found": ["not found", "404"], "soft": True},
    {"name": "CodePen", "url": "https://codepen.io/{u}", "category": "código", "method": "HTTP 404", "not_found": [], "soft": False},
    {"name": "JSFiddle", "url": "https://jsfiddle.net/user/{u}/", "category": "código", "method": "HTTP 404", "not_found": [], "soft": False},
    {"name": "Exercism", "url": "https://exercism.org/profiles/{u}", "category": "código", "method": "HTTP 404", "not_found": [], "soft": False},
    {"name": "TryHackMe", "url": "https://tryhackme.com/p/{u}", "category": "seguridad", "method": "HTTP 404", "not_found": [], "soft": False},
    {"name": "Reddit", "url": "https://www.reddit.com/user/{u}", "category": "social", "method": "marcador de texto", "not_found": ["nobody on reddit goes by that name", "page not found"], "soft": False},
    {"name": "Hacker News", "url": "https://news.ycombinator.com/user?id={u}", "category": "social", "method": "API pública Hacker News", "not_found": [], "soft": False, "api": "hackernews"},
    {"name": "DEV", "url": "https://dev.to/{u}", "category": "blog", "method": "API pública DEV", "not_found": [], "soft": False, "api": "dev"},
    {"name": "Hashnode", "url": "https://hashnode.com/@{u}", "category": "blog", "method": "marcador + SPA", "not_found": ["not found", "404"], "soft": True},
    {"name": "Twitch", "url": "https://www.twitch.tv/{u}", "category": "streaming", "method": "marcador de texto", "not_found": ["page not found"], "soft": False},
    {"name": "YouTube", "url": "https://www.youtube.com/@{u}", "category": "video", "method": "marcador + SPA", "not_found": ["this page isn't available", "404"], "soft": True},
    {"name": "TikTok", "url": "https://www.tiktok.com/@{u}", "category": "video", "method": "marcador + muro", "not_found": ["couldn't find this account", "page not available"], "soft": True},
    {"name": "Instagram", "url": "https://www.instagram.com/{u}/", "category": "social", "method": "API/HTML público Instagram", "not_found": ["sorry, this page isn't available", "page not found"], "soft": True, "api": "instagram"},
    {"name": "Facebook", "url": "https://www.facebook.com/{u}", "category": "social", "method": "muro de login", "not_found": ["content isn't available", "the link you followed may be broken"], "soft": True},
    {"name": "Threads", "url": "https://www.threads.net/@{u}", "category": "social", "method": "muro de login", "not_found": ["this page isn't available"], "soft": True},
    {"name": "Mastodon", "url": "https://mastodon.social/@{u}", "category": "social", "method": "API pública mastodon.social", "not_found": [], "soft": False, "api": "mastodon", "note": "Solo se comprueba mastodon.social; puede existir en otra instancia."},
    {"name": "X (Twitter)", "url": "https://x.com/{u}", "category": "social", "method": "muro de login", "not_found": ["this account doesn’t exist", "this account doesn't exist", "log in to x"], "soft": True},
    {"name": "Telegram", "url": "https://t.me/{u}", "category": "mensajería", "method": "marcador + SPA", "not_found": [], "soft": True},
    {"name": "Keybase", "url": "https://keybase.io/{u}", "category": "identidad", "method": "API pública Keybase", "not_found": [], "soft": False, "api": "keybase"},
    {"name": "Pinterest", "url": "https://www.pinterest.com/{u}/", "category": "social", "method": "muro de login", "not_found": [], "soft": True},
    {"name": "Flickr", "url": "https://www.flickr.com/people/{u}", "category": "fotos", "method": "HTTP 404", "not_found": [], "soft": False},
    {"name": "Vimeo", "url": "https://vimeo.com/{u}", "category": "video", "method": "API pública Vimeo", "not_found": [], "soft": False, "api": "vimeo"},
    {"name": "SoundCloud", "url": "https://soundcloud.com/{u}", "category": "audio", "method": "marcador de texto", "not_found": ["we can't find that user", "404"], "soft": False},
    {"name": "Spotify", "url": "https://open.spotify.com/user/{u}", "category": "audio", "method": "marcador + SPA", "not_found": ["page not found", "not found"], "soft": True},
    {"name": "Steam", "url": "https://steamcommunity.com/id/{u}", "xml": "https://steamcommunity.com/id/{u}?xml=1", "category": "gaming", "method": "XML público de Steam", "not_found": ["the specified profile could not be found"], "found": ["<profile"], "soft": False},
    {"name": "Minecraft", "url": "https://namemc.com/profile/{u}", "category": "gaming", "method": "API pública Mojang", "not_found": [], "soft": False, "api": "minecraft"},
    {"name": "Roblox", "url": "https://www.roblox.com/search/users?keyword={u}", "category": "gaming", "method": "API pública Roblox", "not_found": [], "soft": False, "api": "roblox"},
    {"name": "Dribbble", "url": "https://dribbble.com/{u}", "category": "diseño", "method": "HTTP 404", "not_found": [], "soft": False},
    {"name": "DeviantArt", "url": "https://www.deviantart.com/{u}", "category": "arte", "method": "marcador + SPA", "not_found": ["page not found", "404"], "soft": True},
    {"name": "About.me", "url": "https://about.me/{u}", "category": "identidad", "method": "HTTP 404", "not_found": [], "soft": False},
    {"name": "Linktree", "url": "https://linktr.ee/{u}", "category": "identidad", "method": "HTTP 404", "not_found": [], "soft": False},
    {"name": "Patreon", "url": "https://www.patreon.com/{u}", "category": "financiación", "method": "HTTP 404", "not_found": [], "soft": False},
    {"name": "Cafecito", "url": "https://cafecito.app/{u}", "category": "financiación", "method": "HTTP 404", "not_found": ["page not found", "not found"], "soft": True},
    {"name": "OnlyFans", "url": "https://onlyfans.com/{u}", "category": "financiación", "method": "perfil público / muro", "not_found": ["page not found", "user not found"], "soft": True, "note": "OnlyFans puede pedir edad o login; abrí el perfil y confirmá manualmente."},
    {"name": "Ko-fi", "url": "https://ko-fi.com/{u}", "category": "financiación", "method": "HTTP 404", "not_found": [], "soft": False},
    {"name": "Snapchat", "url": "https://www.snapchat.com/add/{u}", "category": "social", "method": "muro de login", "not_found": [], "soft": True},
    {"name": "VK", "url": "https://vk.com/{u}", "category": "social", "method": "marcador + muro", "not_found": ["user not found"], "soft": True},
]
