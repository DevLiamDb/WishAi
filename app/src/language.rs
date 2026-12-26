// Langue de l'icône, des notifications et des erreurs. Même règle que src/language.py :
// le choix fait dans l'application, sinon la langue du système. Les textes viennent de src/languages/en.json.
use std::collections::HashMap;
use std::sync::OnceLock;

use serde_json::Value;

static TEXTES: OnceLock<HashMap<String, String>> = OnceLock::new();

pub fn courante() -> &'static str {
    let choix = crate::racine()
        .and_then(|d| std::fs::read_to_string(d.join("system").join("langue.json")).ok())
        .and_then(|s| serde_json::from_str::<Value>(&s).ok());
    match choix.as_ref().and_then(|v| v["langue"].as_str()) {
        Some("fr") => "fr",
        Some("en") => "en",
        _ if crate::systeme::en_francais() => "fr",
        _ => "en",
    }
}

pub fn tr(texte: &str) -> String {
    if courante() == "fr" {
        return texte.into();
    }
    let textes = TEXTES.get_or_init(|| serde_json::from_str(include_str!("../../src/languages/en.json")).unwrap_or_default());
    textes.get(texte).cloned().unwrap_or_else(|| texte.into())
}

/// `tr`, puis {0}, {1}… remplacés par les valeurs.
pub fn trf(texte: &str, valeurs: &[&str]) -> String {
    let mut reste = tr(texte);
    let mut resultat = String::new();
    while let Some(debut) = reste.find('{') {
        let valeur = reste[debut + 1..].split_once('}').and_then(|(n, _)| n.parse::<usize>().ok()).and_then(|n| valeurs.get(n));
        let fin = debut + reste[debut..].find('}').map_or(1, |f| f + 1);
        resultat.push_str(&reste[..debut]);
        resultat.push_str(valeur.copied().unwrap_or(&reste[debut..fin]));
        reste = reste[fin..].to_string();
    }
    resultat + &reste
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn textes_lisibles() {
        let textes: HashMap<String, String> = serde_json::from_str(include_str!("../../src/languages/en.json")).unwrap();
        assert!(textes.contains_key("Ouvrir WishAI"));
    }

    #[test]
    fn trous_remplaces_une_seule_fois() {
        assert_eq!(trf("x {0} : {1} {2}", &["{1}", "b"]), "x {1} : b {2}");
    }
}
