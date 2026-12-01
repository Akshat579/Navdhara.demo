(() => {
const API = "http://127.0.0.1:8000";
const token = sessionStorage.getItem("navdhara_token");
if (!token) { location.replace("login.html"); return; }
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#039;"}[c]));
async function api(path, options={}) {
 const response = await fetch(API + path, { ...options, headers: { "Content-Type":"application/json", Authorization:"Bearer "+token, ...(options.headers||{}) } });
 const data = await response.json().catch(()=>({}));
 if (!response.ok) throw new Error(data.detail?.message || data.detail || data.message || "Request failed");
 return data;
}
function consultationForm(id) {
 return '<form class="vet-form" data-consultation="'+id+'">'+
 '<label>Clinical observations<textarea name="clinical_observations" required placeholder="Examination findings…"></textarea></label>'+
 '<label>Assessment / diagnosis<textarea name="assessment" required placeholder="Your clinical assessment…"></textarea></label>'+
 '<label class="wide">Advice to farmer<textarea name="advice" required placeholder="Care instructions, monitoring and precautions…"></textarea></label>'+
 '<label>Prescription / medicine<textarea name="prescription" placeholder="Medicine name and strength"></textarea></label>'+
 '<label>Dosage<textarea name="dosage" placeholder="Dose and frequency"></textarea></label>'+
 '<label>Route of administration<input name="route" placeholder="Oral / IM / topical…"></label>'+
 '<label>Duration<input name="duration" placeholder="e.g. 3 days"></label>'+
 '<label>Milk withdrawal period<input name="withdrawal_period_milk" placeholder="If applicable"></label>'+
 '<label>Meat withdrawal period<input name="withdrawal_period_meat" placeholder="If applicable"></label>'+
 '<label>Follow-up date<input type="date" name="follow_up_date"></label>'+
 '<label><span><input type="checkbox" name="issue_prescription"> Issue as prescription</span></label>'+
 '<div class="wide"><button class="primary-button" type="submit">Save clinical note</button><span class="vet-form-message vet-note"></span></div></form>';
}
async function renderCases() {
 const data = await api("/veterinary/dashboard");
 document.getElementById("vetFarm").textContent = data.farm.farm_name + " · " + data.farm.farm_location;
 document.getElementById("vetName").textContent = data.veterinarian.name;
 document.getElementById("vetCredentials").textContent = data.veterinarian.qualification + " · Reg. " + data.veterinarian.registration_number;
 const profileName=document.getElementById("profileDisplayName");
 const profileRole=document.getElementById("profileDisplayRole");
 const avatar=document.getElementById("profileAvatar");
 if(profileName) profileName.textContent=data.veterinarian.name;
 if(profileRole) profileRole.textContent="Veterinarian";
 if(avatar) avatar.textContent=(data.veterinarian.name||"V").trim().charAt(0).toUpperCase();
 const dropdownName=document.getElementById("dropdownName");
 if(dropdownName) dropdownName.textContent=data.veterinarian.name;
 const dropdownFarm=document.getElementById("dropdownFarm");
 if(dropdownFarm) dropdownFarm.textContent=data.farm.farm_name;
 document.getElementById("vetCowCount").textContent = data.cow_count;
 document.getElementById("vetOpenCount").textContent = data.open_case_count;
 document.getElementById("vetCaseCount").textContent = data.cases.length;
 const cowBox = document.getElementById("vetCowDirectory");
 cowBox.innerHTML = data.cows.length ? data.cows.map(c => '<button class="vet-card" type="button" data-vet-cow="'+esc(c.cow_tag)+'"><strong>'+esc(c.name)+' · '+esc(c.cow_tag)+'</strong><span class="vet-meta">'+esc(c.breed||"Breed not specified")+' · View health overview</span></button>').join("") : '<div class="vet-empty">No cows registered in this farm.</div>';
 const box = document.getElementById("vetCases");
 if (!data.cases.length) { box.innerHTML='<div class="vet-empty">No health cases have been reported by this farm yet.</div>'; return; }
 box.innerHTML = data.cases.map(c => '<article class="vet-card"><div class="vet-top"><div><h3>'+esc(c.cow_name)+' · '+esc(c.cow_tag)+'</h3><p class="vet-meta">Reported by '+esc(c.reported_by_name)+' · '+esc(c.created_at)+'</p></div><span class="vet-severity '+esc(c.severity)+'">'+esc(c.severity.toUpperCase())+' · '+esc(c.status)+'</span></div>'+
 '<p><strong>Symptoms:</strong> '+esc(c.symptoms)+'</p>'+
 '<p class="vet-meta">Observed since: '+esc(c.observed_since||"Not specified")+' · Appetite: '+esc(c.appetite_change||"Not specified")+' · Milk change: '+esc(c.milk_production_change||"Not specified")+' · Temperature: '+esc(c.measured_temperature_c==null?"Not recorded":c.measured_temperature_c+" °C")+'</p>'+
 (c.additional_notes?'<p><strong>Farmer notes:</strong> '+esc(c.additional_notes)+'</p>':'')+
 '<div class="vet-consult"><h4>Clinical response</h4>'+consultationForm(c.id)+'<div class="vet-prescription" id="consultations-'+c.id+'">Loading previous clinical notes…</div></div></article>').join("");
 for (const c of data.cases) {
  try {
   const history = await api("/veterinary/cases/"+c.id+"/consultations");
   const target = document.getElementById("consultations-"+c.id);
   target.innerHTML = history.items.length ? history.items.map(x=>'<p><strong>'+esc(x.veterinarian_name)+'</strong> · '+esc(x.created_at)+'<br>'+esc(x.assessment)+'<br>'+esc(x.advice)+(x.prescription?'<br><strong>Prescription ('+esc(x.prescription_status)+'):</strong> '+esc(x.prescription)+' · '+esc(x.dosage||""):'')+'</p>').join("") : '<span class="vet-note">No clinical response recorded yet.</span>';
  } catch(e) {}
 }
}
document.addEventListener("click", async event => {
 const button = event.target.closest("[data-vet-cow]");
 if (!button) return;
 const target = document.getElementById("vetCowHealthDetail");
 target.innerHTML = '<div class="vet-empty">Loading cow health history…</div>';
 try {
  const data = await api("/veterinary/cows/"+encodeURIComponent(button.dataset.vetCow)+"/health-overview");
  target.innerHTML = '<article class="vet-card"><h3>'+esc(data.cow.name)+' · '+esc(data.cow.cow_tag)+' — Health overview</h3>'+
   '<h4>Previous health records</h4>'+(data.health_records.length?data.health_records.map(r=>'<p><strong>'+esc(r.title)+'</strong> · '+esc(r.record_date)+'<br>'+esc(r.description||"")+'<br>Veterinarian: '+esc(r.veterinarian||"Not specified")+' · Medication: '+esc(r.medication||"None recorded")+'</p>').join(""):'<p class="vet-note">No previous health records.</p>')+
   '<h4>Milk production history</h4>'+(data.milk_records.length?data.milk_records.map(r=>'<p>'+esc(r.production_date)+' · '+esc(r.total_litres)+' L total</p>').join(""):'<p class="vet-note">No milk-production records.</p>')+
   '<h4>Milking sensor history</h4>'+(data.milking_sensor_sessions.length?data.milking_sensor_sessions.map(r=>'<p>'+esc(r.recorded_at)+' · '+esc(r.milking_period)+' · '+esc(r.milk_weight_kg)+' kg · pH '+esc(r.milk_ph??"—")+' · Turbidity '+esc(r.turbidity_ntu??"—")+' · '+esc(r.overall_screening_status??"Not screened")+'</p>').join(""):'<p class="vet-note">No sensor-based milking sessions.</p>')+
   '<h4>Reported health concerns</h4>'+(data.health_cases.length?data.health_cases.map(c=>'<p>'+esc(c.created_at)+' · '+esc(c.severity)+' · '+esc(c.status)+'<br>'+esc(c.symptoms)+'</p>').join(""):'<p class="vet-note">No reported concerns.</p>')+'</article>';
  target.scrollIntoView({behavior:"smooth",block:"start"});
 } catch(e) { target.innerHTML='<div class="vet-empty">'+esc(e.message)+'</div>'; }
});
document.addEventListener("submit", async event => {
 const form = event.target.closest("form[data-consultation]");
 if (!form) return;
 event.preventDefault();
 const button = form.querySelector("button[type=submit]");
 const message = form.querySelector(".vet-form-message");
 const values = Object.fromEntries(new FormData(form).entries());
 values.issue_prescription = form.elements.issue_prescription.checked;
 values.follow_up_date = values.follow_up_date || null;
 if (values.issue_prescription && !values.prescription.trim()) { message.textContent="Enter prescription details before issuing."; return; }
 button.disabled = true; message.textContent="Saving…";
 try {
  const result = await api("/veterinary/cases/"+form.dataset.consultation+"/consultations",{method:"POST",body:JSON.stringify(values)});
  message.textContent = result.message;
  form.reset();
  await renderCases();
 } catch(e) { message.textContent=e.message; }
 finally { button.disabled=false; }
});
document.getElementById("vetLogout").addEventListener("click",()=>{sessionStorage.removeItem("navdhara_token");sessionStorage.removeItem("navdhara_user");sessionStorage.removeItem("navdhara_farm");location.replace("login.html");});
document.getElementById("vetRefresh")?.addEventListener("click", async () => {
 const button=document.getElementById("vetRefresh"); button.disabled=true;
 button.innerHTML="<span>↻</span> Refreshing…";
 try { await renderCases(); } catch(error) { showLoadError(error); }
 finally { button.disabled=false; button.innerHTML="<span>↻</span> Refresh records"; }
});
document.getElementById("vetCowSearch")?.addEventListener("input", event => {
 const query=event.target.value.trim().toLowerCase();
 document.querySelectorAll("#vetCowDirectory [data-vet-cow]").forEach(card => {
  card.hidden=!card.textContent.toLowerCase().includes(query);
 });
});
function showLoadError(error) {
 const message=esc(error.message||"Could not load veterinary records.");
 ["vetFarm","vetCowDirectory","vetCases"].forEach(id=>{
  const el=document.getElementById(id); if(el) el.innerHTML='<div class="vet-empty">Unable to load records: '+message+'. Check your connection and use Refresh records.</div>';
 });
 ["vetCowCount","vetOpenCount","vetCaseCount"].forEach(id=>{const el=document.getElementById(id);if(el)el.textContent="—";});
}
renderCases().catch(showLoadError);
})();