<div align="right">

[🇬🇧 English](../DATASETS.md) | 🇫🇷 Français

</div>

# 📚 Bibliothèque de Datasets — WishAI

**109 datasets curatés**, testés et organisés par domaine. Accessibles directement depuis `library.html`.  
En plus de cette sélection : **150 000+ datasets** via la recherche HuggingFace en direct, et des milliers de dépôts GitHub via l'onglet GitHub.

---

## 🌐 Web & Corpus Généraux (13)

| Dataset | Langue | Description |
|---------|--------|-------------|
| **FineWeb** | 🇬🇧 | Le standard actuel pour entraîner les LLMs professionnels. |
| **FineWeb-Edu** | 🇬🇧 | FineWeb filtré sur le contenu éducatif uniquement. |
| **RedPajama** | 🇬🇧 | Reproduction open-source des données LLaMA : Wikipedia, C4, GitHub, Books, ArXiv. 1.2T tokens. |
| **RefinedWeb** | 🇬🇧 | Web ultra-filtré pour entraîner Falcon. 968B tokens de très haute qualité. |
| **Dolmino** | 🇬🇧 | Dataset de préentraînement AI2 : web, code, académique, livres. Licence ouverte. |
| **OpenWebText** | 🇬🇧 | Réplication des données ayant servi à entraîner GPT-2. |
| **C4 (Google)** | 🇬🇧 | Corpus web propre utilisé pour entraîner T5 et Flan. |
| **Common Crawl Anglais** | 🇬🇧 | Web brut en anglais, extrêmement massif. |
| **mC4 Français** | 🇫🇷 | Texte web massif nettoyé par Google. Idéal pour la variété lexicale. |
| **Common Crawl FR** | 🇫🇷 | Web brut extrait directement depuis Common Crawl. |
| **Common Crawl Multilingue** | 🌍 | Web brut dans toutes les langues. Extrêmement massif. |
| **mC4 Multilingue** | 🌍 | Version multilingue de C4 : 101 langues, 26 To de texte propre. |
| **CC-100** | 🌍 | Web crawl en 100 langues filtré depuis CommonCrawl. Base de XLM-R. |

---

## 📖 Encyclopédies & Wikis (29)

| Dataset | Langue | Articles |
|---------|--------|---------|
| **Wikipedia Français** | 🇫🇷 | 2,6M articles |
| **Wikipedia Anglais** | 🇬🇧 | 6,7M articles |
| **Wikitext-103** | 🇬🇧 | Extrait formaté, idéal pour prototyper |
| **Wikipedia Allemand** | 🇩🇪 | 2,8M articles |
| **Wikipedia Espagnol** | 🇪🇸 | 1,8M articles |
| **Wikipedia Russe** | 🇷🇺 | 1,9M articles |
| **Wikipedia Japonais** | 🇯🇵 | 1,4M articles |
| **Wikipedia Néerlandais** | 🇳🇱 | 2,1M articles |
| **Wikipedia Suédois** | 🇸🇪 | 2,6M articles |
| **Wikipedia Polonais** | 🇵🇱 | 1,5M articles |
| **Wikipedia Vietnamien** | 🇻🇳 | 1,3M articles |
| **Wikipedia Persan** | 🇮🇷 | 930k articles |
| **Wikipedia Arabe** | 🇸🇦 | 1,2M articles |
| **Wikipedia Ukrainien** | 🇺🇦 | 1,3M articles |
| **Wikipedia Turc** | 🇹🇷 | 490k articles |
| **Wikipedia Coréen** | 🇰🇷 | 690k articles |
| **Wikipedia Hongrois** | 🇭🇺 | 540k articles |
| **Wikipedia Finnois** | 🇫🇮 | 535k articles |
| **Wikipedia Tchèque** | 🇨🇿 | 500k articles |
| **Wikipedia Norvégien** | 🇳🇴 | 600k articles |
| **Wikipedia Indonésien** | 🇮🇩 | 680k articles |
| **Wikipedia Portugais** | 🇧🇷 | 1M+ articles |
| **Wikipedia Chinois** | 🇨🇳 | 1,3M articles |
| **Wikipedia Hindi** | 🇮🇳 | 160k articles |
| **Wikipedia Hébreu** | 🇮🇱 | 320k articles |
| **Wikipedia Roumain** | 🇷🇴 | 400k articles |
| **Wikipedia Danois** | 🇩🇰 | 290k articles |
| **Wikipedia Thaï** | 🇹🇭 | 160k articles |
| **Wikipedia Italien** | 🇮🇹 | 1,8M articles |

---

## 📚 Littérature & Fiction (5)

| Dataset | Langue | Description |
|---------|--------|-------------|
| **Project Gutenberg FR** | 🇫🇷 | Hugo, Zola, Verne, Maupassant — domaine public. |
| **Books3 (The Pile)** | 🇬🇧 | 200 000+ livres numérisés. |
| **BookCorpus** | 🇬🇧 | 11k livres indépendants. Données de base de BERT et GPT-2. |
| **TinyStories** | 🇬🇧 | Histoires simples. Idéal pour les petits modèles. |
| **Poetry Foundation** | 🇬🇧 | 10k poèmes classiques et contemporains. |

---

## 🤖 Instructions & Alignement (13)

Ces datasets transforment un modèle brut en **assistant** capable de suivre des instructions.

| Dataset | Langue | Volume | Particularité |
|---------|--------|--------|---------------|
| **OpenHermes 2.5** | 🇬🇧 | 1M | Généré par GPT-4. Meilleur pour l'instruction tuning. |
| **SlimOrca** | 🇬🇧 | 517k | Sous-ensemble de très haute qualité sélectionné depuis OpenOrca. |
| **UltraFeedback** | 🇬🇧 | 254k | Évaluations GPT-4 pour l'apprentissage par préférence (DPO). |
| **Evol-Instruct** | 🇬🇧 | 250k | Instructions évoluées automatiquement par WizardLM. |
| **UltraChat 200k** | 🇬🇧 | 200k | Conversations synthétiques de haute qualité. |
| **Helpful & Harmless RLHF** | 🇬🇧 | 170k | Anthropic : comparaisons humaines pour l'alignement. |
| **Capybara** | 🇬🇧 | — | 16 domaines académiques, multi-tour. |
| **Airoboros** | 🇬🇧 | — | Auto-généré : raisonnement, code, créativité, maths. |
| **Dolly 15k** | 🇬🇧 | 15k | Écrit par de vrais humains. Ton naturel. |
| **Alpaca Clean** | 🇬🇧 | 52k | Stanford. Les données d'instruction tuning originales. |
| **OpenAssistant OASST1** | 🌍 | — | Conversations annotées. Qualité exceptionnelle. |
| **SQuAD Français** | 🇫🇷 | — | Compréhension de lecture en français. |
| **SQuAD 2.0** | 🇬🇧 | 150k | Inclut 50k questions sans réponse. |

---

## 💻 Programmation & Code (9)

| Dataset | Spécialité | Description |
|---------|-----------|-------------|
| **CodeSearchNet** | Python | Code associé à ses docstrings. |
| **StackOverflow Q&A** | Débogage | Questions et réponses de développeurs. |
| **CodeContests** | Compétitif | Codeforces, AtCoder, HackerEarth — DeepMind. |
| **APPS** | Compétitif | 10k problèmes avec 3 niveaux de difficulté. |
| **HumanEval** | Benchmark | 164 problèmes Python d'OpenAI. |
| **MBPP** | Benchmark | 974 problèmes Python débutant→intermédiaire. |
| **LeetCode Problems** | Algorithmes | Algorithmes et structures de données. |
| **Python Code Instructions** | Instructions | 18k instructions Python commentées. |
| **Jupyter Notebooks** | Data Science | Notebooks Python publics depuis GitHub. |

---

## 🔢 Mathématiques & Raisonnement (8)

| Dataset | Volume | Description |
|---------|--------|-------------|
| **NuminaMath** | 860k | Olympiades, AMC, AIME, Lean — algèbre, géométrie, combinatoire. |
| **MetaMath** | 395k | Problèmes augmentés depuis GSM8K et MATH. |
| **AQuA-RAT** | 100k | Algèbre avec raisonnement étape par étape. |
| **MATH Competition** | 12,5k | AMC, AIME, MATHCOUNTS — 5 niveaux de difficulté. |
| **GSM8K** | 8,5k | Maths élémentaires avec solutions en langage naturel. |
| **OpenWebMath** | — | Maths de haut niveau avec LaTeX. |
| **Proof-Pile** | — | Preuves mathématiques formelles. |
| **HotpotQA** | 113k | Questions multi-hop sur Wikipedia. |

---

## 🔬 Science & Recherche (4)

| Dataset | Domaine | Description |
|---------|---------|-------------|
| **peS2o** | Tous | 60M articles de Semantic Scholar. |
| **ArXiv ML Papers** | ML/IA | Résumés de recherche en Machine Learning. |
| **OpenWebMath** | Maths | Mathématiques de haut niveau sur le web. |
| **Proof-Pile** | Maths | Preuves et démonstrations formelles. |

---

## ⚕️ Médecine & Santé (2)

| Dataset | Description |
|---------|-------------|
| **PubMed** | Littérature médicale et biologique de référence. |
| **MedQA (USMLE)** | 12k QCM d'examens médicaux avec explications. |

---

## 💬 Dialogues & Conversations (7)

| Dataset | Description |
|---------|-------------|
| **ShareGPT Conversations** | 90k vraies conversations avec ChatGPT. |
| **DailyDialog** | Conversations quotidiennes de haute qualité. |
| **OpenSubtitles** | Millions de répliques de films et séries. |
| **PersonaChat** | Personnages IA avec des traits de personnalité. |
| **Ubuntu Dialogue** | Support technique Ubuntu. |
| **Reddit TL;DR** | Résumés automatiques de discussions Reddit. |
| **Quora Question Pairs** | Paires de questions sémantiquement similaires. |

---

## ❓ Questions & Réponses (3)

| Dataset | Volume | Description |
|---------|--------|-------------|
| **TriviaQA** | 650k | Quiz : histoire, science, culture pop. |
| **Natural Questions** | 307k | Vraies requêtes Google sur Wikipedia. |
| **CommonsenseQA** | 12k | Questions de bon sens sur le monde réel. |

---

## 🔄 Traduction Multilingue (4)

| Dataset | Langues | Description |
|---------|---------|-------------|
| **OPUS-100** | 100 | Corpus de traduction parallèle massif. |
| **Tatoeba** | 400 | 10M+ paires de phrases créées par la communauté. |
| **ParaCrawl** | 23 → EN | Corpus parallèle extrait du web. |
| **Europarl Français** | FR/EU | Débats du Parlement européen. |

---

## 📰 Actualités & Presse (3)

| Dataset | Description |
|---------|-------------|
| **CC-News** | Actualités mondiales depuis Common Crawl. |
| **CC-News Corpus** | 200k articles/jour, 60+ langues. |
| **French News** | Le Monde, Figaro, Libération, AFP. |

---

## 🎓 Éducation (4)

| Dataset | Description |
|---------|-------------|
| **FineWeb-Edu** | Web filtré pour le contenu éducatif. |
| **Cosmopedia** | 2,7M textes éducatifs synthétiques (Mixtral). |
| **Open Textbooks** | Manuels scolaires open-source (maths, sciences, économie). |
| **KhanAcademy Content** | Explications structurées du collège au lycée. |

---

## ⚖️ Droit & Finance (3)

| Dataset | Domaine | Description |
|---------|---------|-------------|
| **The Pile of Law** | Droit | 250 Go de jurisprudence US, UE, UK. |
| **Financial News** | Finance | Bloomberg, Reuters, CNBC. |
| **Finance Instruct** | Finance | Q&R financières : rapports annuels, analyse boursière. |

---

## 🧠 Philosophie, Histoire & Culture (2)

| Dataset | Description |
|---------|-------------|
| **PhilPapers** | Articles de philosophie académique. |
| **HackerNews (The Pile)** | Discussions tech de haut niveau. |

---

## 🧭 Comment choisir ?

| Objectif | Datasets recommandés |
|----------|---------------------|
| **Modèle français général** | Wikipedia FR + mC4 + Gutenberg FR |
| **Assistant intelligent** | OpenHermes 2.5 + UltraChat + SlimOrca |
| **Copilote de code** | CodeSearchNet + CodeContests + APPS + HumanEval |
| **Modèle mathématique** | NuminaMath + MetaMath + GSM8K + MATH |
| **Médical** | PubMed + MedQA |
| **Multilingue** | mC4 Multi + CC-100 + OPUS-100 + Wikipedia (toutes langues) |
| **Juridique** | Pile of Law + French Legal Texts |
| **Tout-en-un** | RedPajama ou Dolmino (corpus de préentraînement complets) |

---

*Accès via le bouton **📚 Bibliothèque** dans le dashboard, ou `python src/telecharger.py`.*  
*En plus des 109 datasets curatés : **150 000+** via HuggingFace en direct · **GitHub** · **Papers with Code**.*
