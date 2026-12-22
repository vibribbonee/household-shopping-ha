const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const TRIP_STATUS = {printing:'Sending', sent:'Lists sent', attention:'Needs attention', finished:'Done'};
const LIST_STATUS = {ready:'waiting', sending:'sending', sent:'sent', empty:'nothing to buy', cancelled:'undone', uncertain:'check the paper'};
// "[Market] 2x Milk (Sam)" as the integration writes it (parse_item in model.py); anything else is a plain item.
const parseItem = summary => {
  const match = /^\[([^\]]+)\]\s*(?:(\d+)x\s+)?(.+?)(?:\s+\(([^()]*)\))?$/.exec(summary);
  if (match) return {store: match[1], quantity: Number(match[2] || 1), item: match[3], requester: match[4] || ''};
  const plain = /^\s*(?:(\d+)\s*x\s+)?(.*?)\s*$/.exec(summary);
  return {store: '', quantity: Number(plain[1] || 1), item: plain[2], requester: ''};
};
class HouseholdShoppingCard extends HTMLElement {
  static getStubConfig() { return {}; }
  setConfig(config) { this.config=config; if(!this.shadowRoot) this.attachShadow({mode:'open'}); }
  getCardSize() { return 8; }
  connectedCallback() { this.clock=setInterval(()=>this.countdown(),1000); if(this._hass) this.follow(); }
  disconnectedCallback() { clearInterval(this.clock); this.unfollow(); }
  unfollow() { this.listEntity=null; this.unsubscribe?.then(stop=>stop?.()); this.unsubscribe=null; }
  // The to-do list itself, live: items added by voice or in the to-do dashboard show up too.
  follow() {
    const entity=this.shoppingList;
    if(!this.isConnected || this.listEntity===entity) return;
    this.unfollow();
    if(!entity) return;
    this.listEntity=entity;
    this.unsubscribe=this._hass.connection.subscribeMessage(event=>{this.items=event.items;this.renderItems();},{type:'todo/item/subscribe',entity_id:entity})
      .catch(()=>{this.listEntity=null;this.items=null;this.renderItems();});
  }
  set hass(hass) {
    this._hass=hass;
    // A renamed sensor is still found: it is the one with the shopping trips.
    const state=hass.states[this.config.entity || 'sensor.household_shopping'] || (!this.config.entity && Object.values(hass.states).find(s=>s.entity_id.startsWith('sensor.') && Array.isArray(s.attributes.trips) && s.attributes.store_tags));
    if(!this.ready) this.build();
    const missing=!state || ['unavailable','unknown'].includes(state.state);
    this.shadowRoot.querySelector('#missing').hidden=!missing;
    this.shadowRoot.querySelector('#body').hidden=missing;
    const people=Object.values(hass.states).filter(s=>s.entity_id.startsWith('person.')).map(s=>s.attributes.friendly_name);
    const options=['',...people,'Household'];
    for(const select of this.shadowRoot.querySelectorAll('select.person')) {
      const signature=JSON.stringify(options);
      if(select.dataset.options!==signature) { const previous=select.value; select.innerHTML=options.map(p=>`<option value="${esc(p)}">${esc(p || 'Me')}</option>`).join('') + '<option value="__guest__">Custom guest…</option>'; select.value=previous; select.dataset.options=signature; }
    }
    const stores=state?.attributes.stores || [];
    const storeOptions = JSON.stringify(stores);
    for (const select of this.shadowRoot.querySelectorAll('select.store')) {
      if (select.dataset.options === storeOptions) continue;
      const previous = select.value;
      select.innerHTML = stores.map(name => `<option>${esc(name)}</option>`).join('');
      if (stores.includes(previous)) select.value = previous;
      select.dataset.options = storeOptions;
    }
    this.storeCards = state?.attributes.store_cards || {};
    this.storeTags = state?.attributes.store_tags || {};
    this.storeAliases = state?.attributes.store_aliases || {};
    // Without stores there is nothing to add to or shop at yet.
    const empty = Boolean(state) && !stores.length;
    for (const id of ['list', 'add', 'start']) this.shadowRoot.querySelector('#'+id).closest('section').hidden = empty;
    // One store: nothing to choose.
    for (const select of this.shadowRoot.querySelectorAll('select.store')) select.closest('label').hidden = stores.length === 1;
    if (empty && !this.setupOpened) { this.setupOpened = true; this.shadowRoot.querySelector('#setup').open = true; }
    this.shoppingList = state?.attributes.shopping_list;
    this.follow();
    this.shadowRoot.querySelector('#pair').hidden = !state?.attributes.telegram_available;
    this.shadowRoot.querySelector('#store-empty').hidden = !empty;
    const storeSignature = JSON.stringify([stores, this.storeAliases, this.storeTags, Object.keys(this.storeCards).filter(n => this.storeCards[n])]);
    if (this.storeSignature !== storeSignature) { this.storeSignature = storeSignature; this.renderStores(stores); this.renderItems(); }
    this.shadowRoot.querySelector('#labels').hidden=!state?.attributes.label_available;
    this.printer=state?.attributes.printer_available !== false;
    const trips=(state?.attributes.trips || []).filter(t=>t.status!=='cancelled');
    const signature=JSON.stringify(trips);
    if(this.signature!==signature) { this.signature=signature; this.renderTrips(trips); }
    this.countdown();
  }
  build() {
    this.shadowRoot.innerHTML=`<style>
      :host{display:block;color:var(--primary-text-color)}[hidden]{display:none!important}ha-card{padding:16px}
      h2{margin:0;font-size:20px;font-weight:500}h3{margin:0 0 10px;font-size:16px;font-weight:500}h4{margin:0 0 10px;font-size:15px;font-weight:500}
      p{margin:8px 0;line-height:1.45}.muted,small{color:var(--secondary-text-color)}small{font-size:13px}
      section,#setup{margin-top:20px}#body>section:first-of-type{margin-top:12px}
      form{margin:0}.row{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end}.row+.row{margin-top:10px}
      label{display:flex;flex-direction:column;gap:4px;flex:1 1 0;min-width:110px;font-size:13px;color:var(--secondary-text-color)}label.wide{flex:3 1 0}label.small{flex:0 0 72px;min-width:72px}.row>button{flex:0 0 auto;width:auto;padding:0 16px}.row label{min-width:80px;white-space:nowrap}.row label.wide{min-width:0}.row label.store-pick{flex:2 1 0;min-width:120px}#body{container-type:inline-size}@container (max-width:340px){.row>button{flex:1 1 100%}}
      input,select,button{box-sizing:border-box;margin:0;font:inherit;font-size:15px;color:var(--primary-text-color);border:1px solid var(--divider-color);border-radius:10px;background:var(--card-background-color);padding:0 12px;height:44px;width:100%;max-width:100%}
      button{cursor:pointer;font-weight:500;width:auto;flex:0 0 auto;padding:0 16px}button.primary{background:var(--primary-color);color:var(--text-primary-color,#fff);border-color:transparent}button.quiet{border-color:transparent;background:none;color:var(--primary-color);padding:0 8px}button:disabled{opacity:.5;cursor:wait}
      .group{margin-top:10px}.group>b{display:flex;justify-content:space-between;font-size:14px;font-weight:500;padding-bottom:2px}.group>b span{color:var(--secondary-text-color);font-weight:400}
      .item{display:flex;flex-direction:row;align-items:center;gap:12px;min-height:40px;font-size:15px;color:var(--primary-text-color);cursor:pointer}.item input{width:20px;height:20px;flex:none;accent-color:var(--primary-color)}.item span{flex:1;min-width:0;overflow-wrap:anywhere}.item small{flex:none}.item span{transition:opacity .4s,color .4s}.item.done span{opacity:.45;text-decoration:line-through}
      .line{padding:3px 0;font-size:14px}
      details{margin:8px 0}summary{cursor:pointer;padding:8px 0;font-size:15px}
      .trip{border-top:1px solid var(--divider-color);padding:12px 0 4px}.trip strong{font-weight:500}.actions{margin:10px 0}
      .store-row{display:flex;align-items:center;gap:12px;padding:8px 0;border-top:1px solid var(--divider-color)}.store-row div{flex:1;min-width:0}.store-row strong{font-weight:500}.store-row small{display:block}
      .notice{padding:12px 14px;border-radius:10px;background:var(--secondary-background-color)}#store-form{border:1px solid var(--divider-color);border-radius:12px;padding:14px;margin:8px 0}
      .error{color:var(--error-color);white-space:pre-wrap}#feedback{white-space:pre-wrap;margin-top:12px}#feedback:empty{display:none}
    </style><ha-card><h2>Shopping</h2>
    <p id="missing" class="notice" hidden>Add Household Shopping under Settings → Devices & services.</p>
    <div id="body">
    <p id="store-empty" class="notice" hidden>Add your first store to start the list.</p>
    <section><div id="list"></div></section>
    <section><h3>Add an item</h3><form id="add">
      <div class="row"><label class="wide">Item<input name="item" required maxlength="180" placeholder="Milk" autocomplete="off"></label><label class="small">Quantity<input name="quantity" type="number" inputmode="numeric" min="1" max="100" value="1" required></label></div>
      <div class="row"><label class="store-pick">Store<select name="store" class="store"></select></label><label>For<select name="requester" class="person"></select></label><label id="guest-name" hidden>Guest name<input name="guest" maxlength="40" disabled></label><button class="primary">Add</button></div></form></section>
    <section><h3>Go shopping</h3><form id="start">
      <div class="row"><label class="store-pick">Store<select class="store" name="store"></select></label><label>Who's going<input name="guest_shopper" maxlength="40" placeholder="Me" autocomplete="off"></label><button class="primary">I'm going</button></div>
      <p><small>You then have 5 minutes to add more stores.</small></p></form></section>
    <section id="trips"></section>
    <section id="labels"><h3>Food label</h3><div class="row"><button id="today" class="primary">Print today's date</button></div><details><summary>Another date</summary><form id="label"><div class="row"><label>Opened on<input name="date" type="date" required></label><button>Print</button></div></form></details></section>
    <details id="setup"><summary>Stores</summary><div id="store-list"></div>
      <form id="store-form" hidden>
        <h4 id="store-form-title">Add a store</h4>
        <div class="row"><label class="wide">Name<input name="store" required maxlength="40" placeholder="Supermarket"></label><label>Short name<input name="alias" maxlength="12" placeholder="sm"></label></div>
        <p><small>Optional: <b>[sm] Milk</b> in the to-do list goes to this store.</small></p>
        <div class="row"><label>Loyalty card<input name="loyalty" maxlength="512" placeholder="Card number, qr:CODE or image:cards/store.png"></label></div>
        <p><small>Printed on the receipt. Images come from /config/www.</small></p>
        <div class="row"><label>NFC tag<input name="tag_id" maxlength="100" placeholder="Tag ID from Settings → Tags"></label></div>
        <p><small>Scan it to start a trip here.</small></p>
        <div class="row"><button class="primary">Save</button><button id="cancel-store" type="button">Cancel</button><button id="remove-store" class="quiet" type="button" hidden>Remove store</button></div>
      </form>
      <div class="row"><button id="add-store" type="button">Add store</button><button id="pair" type="button">Connect my Telegram</button></div><div id="feedback" role="status" aria-live="polite"></div></details>
    </div></ha-card>`;
    const storeForm = this.shadowRoot.querySelector('#store-form');
    const removeStore = this.shadowRoot.querySelector('#remove-store');
    const addStore = this.shadowRoot.querySelector('#add-store');
    // Open the form for a new store (no name) or to edit an existing one.
    this.editStore = name => {
      storeForm.hidden = false;
      addStore.hidden = true;
      this.shadowRoot.querySelector('#store-form-title').textContent = name ? `Edit ${name}` : 'Add a store';
      storeForm.elements.store.value = name || '';
      storeForm.dataset.original = name || '';
      storeForm.elements.alias.value = this.storeAliases[name] || '';
      storeForm.elements.loyalty.value = this.storeCards[name] || '';
      storeForm.elements.tag_id.value = this.storeTags[name] || '';
      removeStore.hidden = !name;
      (name ? storeForm.elements.alias : storeForm.elements.store).focus();
    };
    const closeStore = () => { storeForm.hidden = true; addStore.hidden = false; };
    addStore.onclick = () => this.editStore('');
    this.shadowRoot.querySelector('#cancel-store').onclick = closeStore;
    storeForm.onsubmit = async event => {
      event.preventDefault();
      const data = Object.fromEntries(new FormData(storeForm));
      const original = storeForm.dataset.original || '';
      if (original && data.store.trim() !== original) {
        if (!confirm(`Rename ${original} to ${data.store.trim()}? Its list items move along.`)) return;
        data.rename_from = original;
      }
      if (await this.call('save_store', data)) closeStore();
    };
    removeStore.onclick = async () => {
      const store = storeForm.elements.store.value;
      if (!store || !confirm(`Remove ${store} and its loyalty card? Receipts and list items stay.`)) return;
      if (await this.call('remove_store', {store})) closeStore();
    };
    const addForm = this.shadowRoot.querySelector('#add');
    addForm.elements.requester.onchange = () => {
      const custom = addForm.elements.requester.value === '__guest__';
      this.shadowRoot.querySelector('#guest-name').hidden = !custom;
      addForm.elements.guest.disabled = !custom;
      addForm.elements.guest.required = custom;
    };
    for(const [id,operation] of [['add','add_item'],['start','start'],['label','food_label']]) this.shadowRoot.querySelector('#'+id).onsubmit=async e=>{
      e.preventDefault();const form=e.currentTarget;const data=Object.fromEntries(new FormData(form));
      if (operation === 'add_item') {
        if (data.requester === '__guest__') {
          data.requester = data.guest.trim();
          if (!data.requester) {
            form.elements.guest.setCustomValidity('Enter a guest name.');
            form.elements.guest.reportValidity();
            form.elements.guest.setCustomValidity('');
            return;
          }
        }
        delete data.guest;
      }
      if(data.quantity)data.quantity=Number(data.quantity);
      if(await this.call(operation,data)) {if(operation==='add_item'){form.elements.item.value='';form.elements.quantity.value=1;form.elements.item.focus();}}
    };
    // Build today's date in the browser's local zone; backend uses HA's local date when empty.
    this.shadowRoot.querySelector('#label input[name=date]').value='';
    this.shadowRoot.querySelector('#today').onclick=()=>this.call('food_label');
    this.shadowRoot.querySelector('#pair').onclick=async()=>{
      const f=this.shadowRoot.querySelector('#feedback');
      try { const result=await this._hass.callWS({type:'call_service',domain:'household_shopping',service:'request',service_data:{operation:'pair_telegram'},return_response:true});
        f.className='';f.textContent=`Send !link ${result.response.code} to the household bot within 10 minutes (for ${result.response.person}).`;
      } catch(e){f.textContent='';this.toast(e.message || String(e));}
    };
    this.ready=true;
  }
  async call(operation,data={}) {
    const feedback=this.shadowRoot.querySelector('#feedback');feedback.className='';feedback.textContent='';
    const buttons=[...this.shadowRoot.querySelectorAll('button')].map(b=>[b,b.disabled]);buttons.forEach(([b])=>b.disabled=true);
    try {await this._hass.callService('household_shopping','request',{operation,...data});if(operation==='food_label')this.toast('Label sent');return true;}
    catch(e){this.toast(e.message || String(e));return false;}
    finally{buttons.forEach(([b,disabled])=>b.disabled=disabled);}
  }
  // Home Assistant's own toast: seen wherever on the card the button was.
  toast(message) { this.dispatchEvent(new CustomEvent('hass-notification',{detail:{message},bubbles:true,composed:true})); }
  renderStores(stores) {
    const list = this.shadowRoot.querySelector('#store-list');
    list.innerHTML = stores.length ? stores.map(name => {
      const details = [this.storeAliases[name] && `[${this.storeAliases[name]}]`, this.storeCards[name] && 'Loyalty card', this.storeTags[name] && 'NFC tag'].filter(Boolean).join(' · ');
      return `<div class="store-row"><div><strong>${esc(name)}</strong>${details?`<small>${esc(details)}</small>`:''}</div><button type="button" data-edit="${esc(name)}">Edit</button></div>`;
    }).join('') : '';
    for (const button of list.querySelectorAll('[data-edit]')) button.onclick = () => this.editStore(button.dataset.edit);
  }
  renderItems() {
    const list=this.shadowRoot?.querySelector('#list');
    if(!list) return;
    if(!this.items) { list.innerHTML=this.shoppingList && !this.listEntity?`<p class="error">Can't read ${esc(this.shoppingList)}.</p>`:''; return; }
    const stores=Object.keys(this.storeAliases || {});
    const named=value=>stores.find(n=>[n,this.storeAliases[n]].some(v=>v && v.toLowerCase()===value.trim().toLowerCase()));
    const groups=new Map(stores.map(n=>[n,[]]));
    for(const todo of this.items.filter(i=>i.status==='needs_action')) {
      const item=parseItem(todo.summary || '');
      const name=item.store?named(item.store) || `Unknown store: ${item.store}`:'Any store';
      if(!groups.has(name)) groups.set(name,[]);
      groups.get(name).push({...item,uid:todo.uid});
    }
    const filled=[...groups].filter(([,items])=>items.length);
    list.innerHTML=filled.length?filled.map(([name,items])=>`<div class="group"><b>${esc(name)}<span>${items.length}</span></b>${items.map(i=>`<label class="item"><input type="checkbox" data-uid="${esc(i.uid)}"><span>${i.quantity>1?`${i.quantity}× `:''}${esc(i.item)}</span>${i.requester && i.requester!=='Household'?`<small>${esc(i.requester)}</small>`:''}</label>`).join('')}</div>`).join(''):'<p class="muted">The list is empty.</p>';
    for(const box of list.querySelectorAll('[data-uid]')) box.onchange=async()=>{
      box.disabled=true;const row=box.closest('.item');row.classList.add('done');
      try { await this._hass.callService('todo','update_item',{item:box.dataset.uid,status:'completed'},{entity_id:this.shoppingList}); }
      catch(e) { box.checked=false;box.disabled=false;row.classList.remove('done');this.toast(e.message || String(e)); }
    };
  }
  countdown(){for(const el of this.shadowRoot?.querySelectorAll('[data-deadline]') || []){const sec=Math.max(0,Math.ceil((new Date(el.dataset.deadline)-Date.now())/1000));el.textContent=sec?`${Math.floor(sec/60)}:${String(sec%60).padStart(2,'0')} to add stores`:'Sending…';}}
  renderTrips(trips) {
    const container=this.shadowRoot.querySelector('#trips');
    container.hidden=!trips.length;
    container.innerHTML='<h3>Trips</h3>' + [...trips].reverse().map(t=>{
      const live=['collecting','sent','attention'].includes(t.status);
      const buttons=t.status==='collecting'?`<button class="primary" data-op="print_now">${this.printer?'Print now':'Send now'}</button>`:live?`<button class="primary" data-op="finish">Done</button><button data-op="reprint">${this.printer?'Reprint':'Send again'}</button>`:'';
      const undo=live?'<button data-op="rollback">Undo</button>':'';
      const details=(t.jobs || []).map(j=>`<details><summary>${esc(j.store)} · ${esc(LIST_STATUS[j.status] || j.status)}</summary>${j.items.map(i=>`<div class="line">${i.quantity>1?`${esc(i.quantity)}× `:''}${esc(i.item)} <small>${esc(i.requester)}</small></div>`).join('')}${live && !['empty','cancelled'].includes(j.status)?`<div class="row actions"><button data-op="reprint" data-store="${esc(j.store)}">${this.printer?'Reprint':'Send again'}</button><button data-op="rollback" data-store="${esc(j.store)}">Undo</button></div>`:''}</details>`).join('');
      return `<div class="trip" data-trip="${esc(t.id)}"><strong>${esc(t.shopper)} · ${esc(t.stores.join(' + '))}</strong><p class="muted">${t.status==='collecting'?`<span data-deadline="${esc(t.deadline)}"></span>`:`${esc(TRIP_STATUS[t.status] || t.status)} · ${esc(new Date(t.created).toLocaleString([],{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}))}`}</p>${t.error?`<p class="error">${esc(t.error)}</p>`:''}<div class="row actions">${buttons}${undo}</div>${details}</div>`;
    }).join('');
    for(const b of container.querySelectorAll('[data-op]')) b.onclick=()=>{
      const op=b.dataset.op; if(['rollback','reprint','finish'].includes(op)&&!confirm(op==='rollback'?'Put the items back on the list?':op==='reprint'?(this.printer?'Print the receipt again? Check the printer first.':'Send the list again?'):'Shopping done? You can no longer undo it.'))return;
      this.call(op,{trip_id:b.closest('[data-trip]').dataset.trip,store:b.dataset.store || ''});
    };

  }
}
// The integration serves this file automatically; an older manual /local copy
// may load too, so register the element and card-picker entry only once.
if(!customElements.get('household-shopping-card')){
  customElements.define('household-shopping-card',HouseholdShoppingCard);
  window.customCards=window.customCards || [];
  window.customCards.push({type:'household-shopping-card',name:'Household Shopping',description:'The shopping list per store, and shopping trips.'});
}
