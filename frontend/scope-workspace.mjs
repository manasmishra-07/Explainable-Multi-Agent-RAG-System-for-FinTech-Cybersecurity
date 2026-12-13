import fs from 'node:fs'
import postcss from 'postcss'
const root=postcss.parse(fs.readFileSync('src/styles.css','utf8'))
root.walkAtRules('import',r=>r.remove())
root.walkRules(rule=>{
 if(rule.parent.type==='atrule'&&rule.parent.name.includes('keyframes'))return
 if(rule.selector===':root'){rule.remove();return}
 rule.selectors=rule.selectors.map(s=>s==='body'?'.workspace-ui':'.workspace-ui '+s)
})
let css=root.toString()
const palette={'#0c111b':'#0a0a0a','#121a27':'#0d0d0e','#172130':'#141413','#141d2b':'#111110','#91a8ff':'#e8821a','#8ea6ef':'#e8821a','#8da6f9':'#e8821a','#8199d7':'#e8821a','#7493ed':'#e8821a','#263142':'#292927','#26354b':'#292927','#1a2434':'#181817','#344156':'#3a3a36','#111c35':'#0a0a0a'}
for(const [a,b] of Object.entries(palette))css=css.replaceAll(a,b)
fs.writeFileSync('src/sentinel/styles/workspace.css',css)
