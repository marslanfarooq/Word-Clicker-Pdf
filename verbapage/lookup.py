"""Word meanings (free dictionaryapi.dev) and optional AI explanations (Gemini or Claude)."""
import json, re, urllib.error, urllib.parse, urllib.request

UA = {"User-Agent": "VerbaPage/2.0"}


class AIError(Exception):
    pass


def _get_json(url, timeout=12):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def candidates(word):
    """The word itself plus simple base forms (plural, -ing, -ed ...), tried in order."""
    w = word.lower()
    out = [w]
    if w.endswith("ies"): out.append(w[:-3] + "y")
    if w.endswith("es"): out.append(w[:-2])
    if w.endswith("s"): out.append(w[:-1])
    if w.endswith("ing"):
        out += [w[:-3], w[:-3] + "e"]
        if len(w) > 5 and w[-4] == w[-5]: out.append(w[:-4])
    if w.endswith("ed"):
        out += [w[:-2], w[:-1]]
        if len(w) > 4 and w[-3] == w[-4]: out.append(w[:-3])
    if w.endswith("ly"): out.append(w[:-2])
    seen, res = set(), []
    for c in out:
        if len(c) >= 2 and c not in seen:
            seen.add(c); res.append(c)
    return res


def parse_entries(word, base, data):
    meanings, syns, phonetic = [], [], ""
    for entry in data:
        phonetic = phonetic or entry.get("phonetic", "") or next(
            (p.get("text", "") for p in entry.get("phonetics", []) if p.get("text")), "")
        for m in entry.get("meanings", []):
            defs = [{"d": d.get("definition", ""), "ex": d.get("example", "")} for d in m.get("definitions", [])[:3]]
            if defs:
                meanings.append({"pos": m.get("partOfSpeech", ""), "defs": defs})
            syns += m.get("synonyms", [])
            for d in m.get("definitions", []):
                syns += d.get("synonyms", [])
    uniq = []
    for s in syns:
        if s.lower() not in [u.lower() for u in uniq] and s.lower() != base:
            uniq.append(s)
    return {"word": word, "base": base, "phonetic": phonetic, "meanings": meanings[:4], "syns": uniq[:8]}


def define(word):
    """Returns {"word","base","phonetic","meanings","syns"} or {"error": "..."}."""
    try:
        for c in candidates(word):
            try:
                data = _get_json("https://api.dictionaryapi.dev/api/v2/entries/en/" + urllib.parse.quote(c))
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    continue
                raise
            info = parse_entries(word, c, data)
            if not info["syns"]:
                try:
                    info["syns"] = [x["word"] for x in _get_json(
                        "https://api.datamuse.com/words?rel_syn=" + urllib.parse.quote(c) + "&max=8")]
                except Exception:
                    pass
            return info
        return {"error": "No definition found for “%s”." % word}
    except Exception:
        return {"error": "Could not reach the dictionary. Check your internet connection."}


def build_explain_prompt(target, context, lang):
    """One prompt for the single "Explanation" tab: a full, easy explanation.
    target  = the text the reader picked (a sentence, or their selection)
    context = the paragraph around it, so the AI understands what it is about."""
    target, context = (target or "").strip()[:3000], (context or "").strip()[:3000]
    p = ("You are a patient teacher. Explain the text below in %s, in plain simple words, so a student who reads it "
         "for the first time fully understands it. Be thorough, not short. Use exactly this layout:\n"
         "**In short:** one clear sentence with the main idea.\n"
         "**Explained step by step:**\n"
         "- 6 to 10 bullet points (start each line with '- '). Each bullet MUST begin with a bold 2-4 word concept label, "
         "like '- **Main idea:** ...'. Then 1-3 sentences: what the text says, "
         "WHY it is so, how the parts connect, and what any technical idea really means in everyday language.\n"
         "**Example:**\n"
         "- one simple real-life example or analogy that makes it easy to picture.\n"
         "**Remember:**\n"
         "- one bullet with the key takeaway.\n"
         "Do not copy the text. Do not just list word definitions (a dictionary does that); explain the ideas.\n\n"
         "Text: %s" % (lang, target))
    if context and context != target and len(context) > len(target):
        p += "\n\n(For background, this text comes from this paragraph: %s)" % context
    return p


def _post(url, headers, body, timeout=45):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"content-type": "application/json", **UA, **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode()).get("error", {})
            msg = msg.get("message") if isinstance(msg, dict) else str(msg)
        except Exception:
            msg = ""
        hint = {400: "The key or model name looks wrong.", 401: "The API key was rejected.",
                403: "The API key was rejected.", 404: "That model is not available - open Settings and use gemini-3.5-flash-lite.",
                429: "Too many requests - wait a moment and try again."}.get(e.code, "")
        raise AIError("%s %s" % (hint, (msg or "HTTP %d" % e.code)[:200]))
    except Exception:
        raise AIError("Could not reach the AI service. Check your internet connection.")


def ask_ai(settings, prompt):
    """settings: dict with provider, geminiKey, claudeKey, geminiModel, claudeModel."""
    if settings["provider"] == "claude":
        key = settings["claudeKey"].strip()
        if not key:
            raise AIError("NOKEY")
        d = _post("https://api.anthropic.com/v1/messages",
                  {"x-api-key": key, "anthropic-version": "2023-06-01"},
                  {"model": settings["claudeModel"], "max_tokens": 2500,
                   "messages": [{"role": "user", "content": prompt}]})
        return "".join(b.get("text", "") for b in d.get("content", [])).strip()
    key = settings["geminiKey"].strip()
    if not key:
        raise AIError("NOKEY")
    d = _post("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % settings["geminiModel"].replace("models/", "").strip(),
              {"x-goog-api-key": key}, {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"maxOutputTokens": 4096}})
    try:
        return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"]).strip()
    except Exception:
        raise AIError("The AI returned no answer. Try again.")