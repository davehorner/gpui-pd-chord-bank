import { View, div } from 'gpui-kit';
import { v_flex } from 'gpui-base';
import { TitleBar, PdTitleBar, PdWorkspace } from 'gpui-component';
import { mountLibrary, dispatch, startMcp } from 'gpui-pd';
import { patchLibrary } from './library.js';
import { config } from './patches.generated.js';

export default class PatchApp extends View {
  init(_props, cx) {
    this.ready = false;
    this.status = `Loading ${config.name}...`;
    this.loadTask = cx.spawn(async cx => {
      try {
        const { manifest, bytes } = await patchLibrary();
        mountLibrary('patch-app', JSON.stringify(manifest), JSON.stringify(bytes));
        dispatch('patch-app', 'example', 'patch-app/main');
        if(config.mcp && (config.mcp===true || config.mcp.enabled!==false)) {
          const endpoint=startMcp(config.mcp===true?0:(config.mcp.port??0));
          console.log(`Pd editor MCP: ${endpoint} (workspace: patch-app)`);
        }
        this.ready = true;
        cx.notify();
      } catch (error) {
        this.status = `Could not load ${config.name}: ${error}`;
        console.error(this.status);
        cx.notify();
      }
    });
  }
  render() {
    return v_flex().size_full()
      .child(this.ready ? PdTitleBar('patch-app', config.name) : config.fullwindow ? div() : TitleBar.new().child(div().text_size(13).child(config.name)))
      .child(div().flex_1().min_h_0().child(this.ready
        ? PdWorkspace('patch-app').size_full() : div().p(16).child(this.status)));
  }
}
