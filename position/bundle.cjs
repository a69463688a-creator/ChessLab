// Build with the pinned dependencies installed under build/position-js.
const path = require('node:path')
const root = path.resolve(__dirname,'..')
const modules = path.resolve(root,'build/position-js/node_modules')
const esbuild = require(path.resolve(modules,'esbuild'))
esbuild.build({
  plugins:[require('./zh/locale.cjs')],
  entryPoints:[path.join(__dirname,'bridge.ts')],nodePaths:[modules],
  outfile:path.join(root,'web/position-core.js'),globalName:'ChessPlans',
  bundle:true,minify:true,metafile:true,format:'iife',platform:'browser',target:'es2020',
  banner:{js:'/*! Includes whatsthisposition (GPL-3.0-or-later) and chess.js (BSD-2-Clause). Sources and notices: position/ */'}
}).then(result=>console.log('Built ChessLab Chinese position analysis from',Object.keys(result.metafile.inputs).length,'modules'))
  .catch(()=>{ process.exitCode=1 })
