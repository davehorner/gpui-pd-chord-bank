// Run this in the JavaScript console to install the nearby automation button.
// The handler is stored in the patch's editable text buffer.
const handler = `
const node = pd.current().nodes.find(n => n.kind === 'obj' && n.text.startsWith('list store ') && n.text.includes(' - '));
if (!node) throw new Error('Chord progression list store not found');
// Only names implemented by this patch's $0-chords table.
const roots = ['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B'];
const qualities = ['maj7','maj9','maj11','maj13','7','9','11','13','m','m7','m9','m11','aug','dim','sus2','sus4'];
const pool = [];
for (const root of roots) for (const quality of qualities) pool.push(root + quality);
const chords = [];
for (let i = 0; i < 8; i++) {
  const index = Math.floor(Math.random() * pool.length);
  const chord = pool.splice(index, 1)[0]; // No repeated root/quality in this progression.
  const inversion = (i % 2 === 0 ? 1 : -1) * (1 + Math.floor(Math.random() * 2));
  chords.push(chord + '(' + inversion + ')');
}
// The original sequencer has sixteen steps: eight fresh chords and eight rests.
const next = 'list store ' + chords.map(chord => chord + ' -').join(' ');
const transport = JSON.parse(pd.command('controls')).find(c => c.path.length === 0 && c.text.startsWith('tgl '));
const playing = transport && transport.value !== 0;
pd.load(pd.source().replace(node.text, next));
const updated = JSON.parse(pd.command('controls')).find(c => c.path.length === 0 && c.text.startsWith('tgl '));
if (updated) pd.command('interact', JSON.stringify({id:updated.id,action:'value',value:playing ? 1 : 0}));
if (playing) pd.start();
pd.print('js automation: ' + next);
`;
const nodes = pd.current().nodes;
if (nodes.some(n => n.text === 'js chord-automation')) {
  pd.print('js automation is already installed');
} else {
  const trigger = nodes.find(n => n.text.startsWith('tgl '));
  if (!trigger) throw new Error('Existing transport trigger not found');
  const bang = pd.add('bng 19 250 50 0 empty empty js\\ automation 0 -10 0 12 #fcfcfc #000000 #000000', trigger.x + 60, trigger.y);
  const script = pd.add('js chord-automation', trigger.x + 60, trigger.y + 75);
  pd.add('text define -k chord-automation', trigger.x + 200, trigger.y);
  pd.connect(bang, 0, script, 0);
  pd.command('save-patch-script', JSON.stringify({name:'chord-automation',source:handler}));
  pd.print('Installed js automation. Press its bang to change chords.');
}