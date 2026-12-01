document.getElementById("vetJoinForm").addEventListener("submit", async event => {
 event.preventDefault();
 const form=event.currentTarget, message=document.getElementById("joinMessage"), button=form.querySelector("button");
 const values=Object.fromEntries(new FormData(form).entries());
 delete values.email;
 button.disabled=true; message.textContent="Creating your assigned veterinarian account…";
 try {
  const response=await fetch("http://127.0.0.1:8000/veterinary/invitations/accept",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(values)});
  const data=await response.json().catch(()=>({}));
  if(!response.ok) throw new Error(data.detail||"Unable to accept invitation.");
  message.textContent="Account created successfully. You can now sign in.";
  form.reset();
 } catch(error) { message.textContent=error.message; }
 finally { button.disabled=false; }
});