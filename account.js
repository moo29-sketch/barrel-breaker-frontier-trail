let signedInAccount = null;
let accountRun = null;

async function accountRequest(action, body) {
  const options = body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  };
  const response = await fetch("/api/" + action, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

async function refreshPrivateHistory() {
  const { account, results } = await accountRequest("profile");
  signedInAccount = account;
  $("authForm").hidden = Boolean(account);
  $("privateAccount").hidden = !account;
  $("accountName").textContent = account ? "Signed in as " + account.display : "";
  if (account) $("nameForm").elements.display.value = account.display;
  const items = results.map(run => {
    const row = document.createElement("li");
    const timing = run.mode === "timed" ? " · " + (run.elapsed / 1000).toFixed(2) + " sec" : "";
    row.textContent = `Stage ${run.level} · ${run.mode} (${run.difficulty}) · ${run.outcome} · ${run.score} pts · ${run.misses} misses${timing}`;
    return row;
  });
  $("privateResults").replaceChildren(...items);
}

function accountStatus(message) {
  $("accountMessage").textContent = message;
}

async function accountAction(action, fields, message) {
  try {
    await accountRequest(action, fields);
    await refreshPrivateHistory();
    accountStatus(message);
    return true;
  } catch (error) {
    accountStatus(error.message);
    return false;
  }
}

function bindAccountForm(id, action, message) {
  $(id).addEventListener("submit", async event => {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form));
    const command = action ?? event.submitter?.value ?? "login";
    if (await accountAction(command, fields, message) && id !== "nameForm") form.reset();
  });
}

function resetAccountRun() {
  accountRun = null;
}

function beginAccountRun() {
  if (!accountRun && signedInAccount && phase === "serve") {
    accountRun = { key: crypto.randomUUID(), username: signedInAccount.username };
  }
}

async function saveAccountRun(outcome) {
  const run = accountRun;
  if (!run) {
    accountStatus("Sign in before launching a stage to save its result to your account.");
    return;
  }
  const result = { ...run, mode, difficulty, level, score, misses, elapsed: Math.round(elapsed * 1000), outcome };
  try {
    await accountRequest("save", result);
    await refreshPrivateHistory();
    accountStatus("Stage result saved to private history.");
  } catch (error) {
    accountStatus("Stage result could not be saved. " + error.message);
  }
}

bindAccountForm("authForm", null, "Signed in.");
bindAccountForm("nameForm", "name", "Display name updated.");
bindAccountForm("passwordForm", "password", "Password updated.");
$("signOut").onclick = () => accountAction("logout", {}, "Signed out.");
refreshPrivateHistory().catch(error => accountStatus(error.message));

