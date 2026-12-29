"""English transcripts of original/<game>/<name>.wav -> lines/asr_en.json (cached).  python tools/transcribe.py [prefix ...]
Text and Whisper's confidence: the game's texts (eva.ini, VOX: strings) stay the first source, this is the check."""
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


ALL = '--all' in sys.argv                                    # the sound effects too: speech may hide among them


def main(prefixes):
    import torch
    from transformers import WhisperForConditionalGeneration, WhisperProcessor
    from ra2voice import audio_io, throttle
    throttle.setup(torch, owner='RA2-ChineseVoice')
    out = os.path.join(ROOT, 'lines', 'asr_en.json')
    done = json.load(open(out, encoding='utf-8')) if os.path.exists(out) else {}
    rows = [r for r in csv.DictReader(open(os.path.join(ROOT, 'lines', 'catalog.csv'), encoding='utf-8-sig'))
            if (r['kind'] != 'other' or r['zh_old'] or ALL) and (not prefixes or r['name'].startswith(tuple(prefixes)))]
    seen = {k.split('/')[1] for k in done}
    todo = [r for r in rows if r['name'] not in seen and not seen.add(r['name'])]      # shared clips are identical in both games
    proc = WhisperProcessor.from_pretrained('openai/whisper-large-v3')
    model = WhisperForConditionalGeneration.from_pretrained('openai/whisper-large-v3', dtype=torch.float16).to('cuda:0')
    for at in range(0, len(todo), 8):
        part = todo[at:at + 8]
        xs = [audio_io.load_mono(os.path.join(ROOT, 'original', r['game'], r['name'] + '.wav'), 16000)[:16000 * 30] for r in part]
        f = proc(xs, sampling_rate=16000, return_tensors='pt').input_features.to('cuda:0', torch.float16)
        with throttle.work(), torch.no_grad():
            g = model.generate(f, language='en', task='transcribe', max_new_tokens=200, return_dict_in_generate=True, output_scores=True)
        lp = model.compute_transition_scores(g.sequences, g.scores, normalize_logits=True).float().cpu()
        for r, s, p in zip(part, proc.batch_decode(g.sequences, skip_special_tokens=True), lp):
            p = p[torch.isfinite(p)]
            done[f"{r['game']}/{r['name']}"] = [s.strip(), round(float(p.mean()), 2) if len(p) else -9]
        json.dump(done, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('FINISHED', len(todo), flush=True)


if __name__ == '__main__':
    main([a for a in sys.argv[1:] if a != '--all'])
