
// Create an ID for this browser's demo session.
let clientId = localStorage.getItem("medinexa_client_id");

if (!clientId) {
    clientId = crypto.randomUUID();
    localStorage.setItem("medinexa_client_id", clientId);
}

const chatMessages = document.getElementById("chatMessages");
const chatForm = document.getElementById("chatForm");
const userInput = document.getElementById("userInput");
const sendButton = document.getElementById("sendButton");


// Add a message safely to the chat screen.
function addMessage(text, type) {
    const message = document.createElement("div");

    message.className = "message " + type;
    message.textContent = text;

    chatMessages.appendChild(message);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}


// Send a question to Python and Gemini.
async function sendMessage(text) {
    if (!text.trim()) return;

    addMessage(text, "user");

    userInput.value = "";
    sendButton.disabled = true;
    sendButton.textContent = "Thinking...";

    try {
        const response = await fetch("/api/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                message: text,
                client_id: clientId
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Something went wrong.");
        }

        addMessage(data.reply, "bot");

    } catch (error) {
        addMessage("Sorry! " + error.message, "bot");
    } finally {
        sendButton.disabled = false;
        sendButton.textContent = "Send ➤";
        userInput.focus();
    }
}


// Chat form
chatForm.addEventListener("submit", function(event) {
    event.preventDefault();
    sendMessage(userInput.value);
});


// Suggested questions
function suggest(question) {
    sendMessage(question);
}


// Load previous chat history
async function loadHistory() {
    try {
        const response = await fetch(
            "/api/history?client_id=" + encodeURIComponent(clientId)
        );

        const data = await response.json();

        if (data.messages.length > 0) {
            chatMessages.innerHTML = "";

            data.messages.forEach(item => {
                addMessage(
                    item.message,
                    item.role === "user" ? "user" : "bot"
                );
            });
        }
    } catch (error) {
        console.log("Could not load previous conversations.");
    }
}


// Add a reminder
const reminderForm = document.getElementById("reminderForm");

reminderForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const medicine = document.getElementById("medicineName").value.trim();
    const time = document.getElementById("reminderTime").value;

    try {
        const response = await fetch("/api/reminders", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                client_id: clientId,
                medicine: medicine,
                time: time
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error);
        }

        alert(data.message);
        reminderForm.reset();
        loadReminders();

    } catch (error) {
        alert(error.message);
    }
});


// Display reminders
async function loadReminders() {
    try {
        const response = await fetch(
            "/api/reminders?client_id=" + encodeURIComponent(clientId)
        );

        const data = await response.json();
        const list = document.getElementById("reminderList");

        list.innerHTML = "";

        data.reminders.forEach(item => {
            const div = document.createElement("div");
            div.className = "reminder-item";

            const details = document.createElement("span");
            details.textContent =
                item.medicine_name + " - " + item.reminder_time;

            const remove = document.createElement("button");
            remove.textContent = "Delete";

            remove.addEventListener("click", () => {
                deleteReminder(item.id);
            });

            div.appendChild(details);
            div.appendChild(remove);
            list.appendChild(div);
        });

    } catch (error) {
        console.log("Could not load reminders.");
    }
}


// Delete a reminder
async function deleteReminder(id) {
    await fetch(
        "/api/reminders/" + id +
        "?client_id=" + encodeURIComponent(clientId),
        { method: "DELETE" }
    );

    loadReminders();
}


// Check reminder times while this page is open.
const notified = new Set();

async function checkReminderTimes() {
    try {
        const response = await fetch(
            "/api/reminders?client_id=" + encodeURIComponent(clientId)
        );

        const data = await response.json();

        const now = new Date();

        const currentTime =
            String(now.getHours()).padStart(2, "0") + ":" +
            String(now.getMinutes()).padStart(2, "0");

        const today = now.toISOString().slice(0, 10);

        data.reminders.forEach(item => {
            const key = today + "-" + item.id;

            if (item.reminder_time === currentTime &&
                !notified.has(key)) {

                notified.add(key);

                alert(
                    "MediNexa AI reminder: " +
                    item.medicine_name +
                    ". Please check your prescribed instructions."
                );
            }
        });

    } catch (error) {
        console.log("Reminder check unavailable.");
    }
}


// Start application
loadHistory();
loadReminders();

setInterval(checkReminderTimes, 30000);
