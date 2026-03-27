let selectedPostId = null;

async function publish(id) {
  try {
    const res = await fetch(`/publish/${id}`, { method: "POST" });
    if (res.ok) {
      location.reload();
    } else {
      const err = await res.json();
      alert("Errore pubblicazione: " + (err.error || "Sconosciuto"));
    }
  } catch (e) {
    alert("Errore rete: " + e.message);
  }
}

async function shuffleTags(id) {
  try {
    const res = await fetch(`/shuffle-hashtags/${id}`, { method: "POST" });
    if (res.ok) {
      const updated = await res.json();
      if (selectedPostId === id) {
        const previewDiv = document.getElementById("preview");
        const previewText = document.getElementById("preview-text");
        if (previewText) previewText.innerText = updated.text || "";
        if (previewDiv) previewDiv.style.display = "block";
      }
    } else {
      const err = await res.json();
      alert("Errore shuffle: " + (err.error || "Sconosciuto"));
    }
  } catch (e) {
    alert("Errore rete: " + e.message);
  }
}

async function selectPost(id) {
  selectedPostId = id;
  try {
    const res = await fetch(`/get-post/${id}`);
    const post = await res.json();
    if (!post || post.error) {
      alert("Post non trovato");
      return;
    }

    const previewText = document.getElementById("preview-text");
    const previewImage = document.getElementById("preview-image");
    const previewDiv = document.getElementById("preview");
    if (!previewDiv) {
      alert("Elemento preview non trovato nel DOM");
      return;
    }

    if (previewText) {
      previewText.innerText = post["Testo del Post"] || "";
    }
    if (previewImage) {
      if (post["Link Immagine"]) {
        previewImage.src = post["Link Immagine"];
        previewImage.style.display = "block";
      } else {
        previewImage.removeAttribute("src");
        previewImage.style.display = "none";
      }
    }
    previewDiv.style.display = "block";

    const previewPublish = document.getElementById("preview-publish");
    const previewShuffle = document.getElementById("preview-shuffle");
    if (previewPublish) previewPublish.onclick = () => publish(id);
    if (previewShuffle) previewShuffle.onclick = () => shuffleTags(id);
  } catch (e) {
    alert("Errore caricamento post: " + e.message);
  }
}

function closePreview() {
  selectedPostId = null;
  const previewDiv = document.getElementById("preview");
  if (previewDiv) {
    previewDiv.style.display = "none";
  }
}

const postList = document.getElementById("post-list");
let draggedItem = null;

if (postList) {
  postList.addEventListener("dragstart", (e) => {
    const item = e.target.closest(".list-group-item");
    if (!item) return;
    draggedItem = item;
    item.classList.add("dragging");
    e.dataTransfer.effectAllowed = "move";
  });

  postList.addEventListener("dragend", (e) => {
    const item = e.target.closest(".list-group-item");
    if (item) item.classList.remove("dragging");
    draggedItem = null;
  });

  postList.addEventListener("dragover", (e) => {
    e.preventDefault();
    const afterEl = getDragAfterElement(postList, e.clientY);
    const dragging = postList.querySelector(".dragging");
    if (!dragging) return;
    if (afterEl == null) {
      postList.appendChild(dragging);
    } else {
      postList.insertBefore(dragging, afterEl);
    }
    const items = postList.querySelectorAll(".list-group-item");
    items.forEach((i) => i.classList.remove("drop-zone"));
    if (afterEl) afterEl.classList.add("drop-zone");
  });

  postList.addEventListener("dragleave", () => {
    const items = postList.querySelectorAll(".list-group-item");
    items.forEach((i) => i.classList.remove("drop-zone"));
  });

  postList.addEventListener("drop", async (e) => {
    e.preventDefault();
    const order = [...postList.querySelectorAll(".list-group-item")].map((li) => parseInt(li.getAttribute("data-id"), 10));
    try {
      const res = await fetch("/update-order", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ order })
      });
      if (res.ok) {
        postList.classList.add("border-success");
        setTimeout(() => postList.classList.remove("border-success"), 1000);
      } else {
        alert("Errore salvataggio ordine");
      }
    } catch (e) {
      alert("Errore rete: " + e.message);
    }
  });
}

function getDragAfterElement(container, y) {
  const elements = [...container.querySelectorAll(".list-group-item:not(.dragging)")];
  return elements.reduce((closest, child) => {
    const box = child.getBoundingClientRect();
    const offset = y - box.top - box.height / 2;
    if (offset < 0 && offset > (closest.offset ?? Number.NEGATIVE_INFINITY)) {
      return { offset: offset, element: child };
    }
    return closest;
  }, { offset: Number.NEGATIVE_INFINITY }).element;
}