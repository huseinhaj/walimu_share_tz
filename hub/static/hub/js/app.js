/* WalimuShare TZ — interactions */
(function () {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  function getCookie(name) {
    const match = document.cookie.match(new RegExp("(^|;\\s*)" + name + "=([^;]*)"));
    return match ? decodeURIComponent(match[2]) : "";
  }

  /* ---- Mobile menu ------------------------------------------------------ */
  const mobileToggle = $("[data-mobile-toggle]");
  const mobileMenu = $("[data-mobile-menu]");
  if (mobileToggle && mobileMenu) {
    mobileToggle.addEventListener("click", () => {
      const open = mobileMenu.classList.toggle("is-open");
      mobileToggle.setAttribute("aria-expanded", String(open));
    });
  }

  /* ---- User dropdown ---------------------------------------------------- */
  const userMenu = $(".user-menu");
  const trigger = $("[data-menu-trigger]");
  if (userMenu && trigger) {
    trigger.addEventListener("click", (event) => {
      event.stopPropagation();
      const open = userMenu.classList.toggle("is-open");
      trigger.setAttribute("aria-expanded", String(open));
    });
    document.addEventListener("click", (event) => {
      if (!userMenu.contains(event.target)) {
        userMenu.classList.remove("is-open");
        trigger.setAttribute("aria-expanded", "false");
      }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        userMenu.classList.remove("is-open");
        trigger.setAttribute("aria-expanded", "false");
      }
    });
  }

  /* ---- Toasts ----------------------------------------------------------- */
  $$("[data-toast-close]").forEach((button) => {
    button.addEventListener("click", () => dismissToast(button.closest(".toast")));
  });
  function dismissToast(toast) {
    if (!toast) return;
    toast.classList.add("is-leaving");
    setTimeout(() => toast.remove(), 260);
  }
  $$(".toast").forEach((toast) => setTimeout(() => dismissToast(toast), 6500));

  /* ---- Region -> district ---------------------------------------------- */
  const regionSelect = $("#id_region");
  const districtSelect = $("#id_district");

  function setDistrictOptions(districts, selectedId = "") {
    if (!districtSelect) return;
    districtSelect.innerHTML = '<option value="">Chagua wilaya</option>';
    districts.forEach((district) => {
      const option = document.createElement("option");
      option.value = district.id;
      option.textContent = district.name;
      if (String(district.id) === String(selectedId)) option.selected = true;
      districtSelect.appendChild(option);
    });
  }

  async function loadDistricts(regionId, selectedId = "") {
    if (!regionId || !districtSelect) return;
    try {
      const response = await fetch(`/api/districts/?region=${encodeURIComponent(regionId)}`);
      const data = await response.json();
      setDistrictOptions(data.districts || [], selectedId);
    } catch (error) {
      /* keep existing options */
    }
  }

  if (regionSelect && districtSelect) {
    regionSelect.addEventListener("change", () => {
      districtSelect.innerHTML = '<option value="">Inapakia wilaya...</option>';
      loadDistricts(regionSelect.value);
      clearSchoolSelection();
    });
    if (regionSelect.value && districtSelect.options.length <= 1) {
      loadDistricts(regionSelect.value, districtSelect.dataset.selected || "");
    }
  }

  /* ---- School autocomplete --------------------------------------------- */
  const schoolInput = $("#id_school_name");
  const schoolIdInput = $("#id_school_id");
  const schoolResults = $("[data-school-results]");
  let schoolTimer = null;

  function clearSchoolSelection() {
    if (schoolIdInput) schoolIdInput.value = "";
  }

  function closeSchoolResults() {
    if (schoolResults) schoolResults.classList.remove("is-open");
  }

  if (schoolInput && schoolResults) {
    const fetchSchools = async () => {
      const query = schoolInput.value.trim();
      const district = districtSelect ? districtSelect.value : "";
      const region = regionSelect ? regionSelect.value : "";
      if (query.length < 2 && !district && !region) return;
      const params = new URLSearchParams();
      if (query.length >= 2) params.set("q", query);
      if (district) params.set("district", district);
      else if (region) params.set("region", region);
      try {
        const response = await fetch(`/api/schools/?${params.toString()}`);
        const data = await response.json();
        schoolResults.innerHTML = "";
        if (!data.schools || !data.schools.length) {
          schoolResults.classList.remove("is-open");
          return;
        }
        data.schools.forEach((school) => {
          const button = document.createElement("button");
          button.type = "button";
          button.className = "ac-item";
          button.innerHTML = `<strong>${escapeHtml(school.name)}</strong><small>${escapeHtml(school.district)} • ${escapeHtml(school.region)}</small>`;
          button.addEventListener("click", () => {
            schoolInput.value = school.name;
            if (schoolIdInput) schoolIdInput.value = school.id;
            closeSchoolResults();
          });
          schoolResults.appendChild(button);
        });
        schoolResults.classList.add("is-open");
      } catch (error) {
        closeSchoolResults();
      }
    };

    schoolInput.addEventListener("input", () => {
      clearSchoolSelection();
      window.clearTimeout(schoolTimer);
      schoolTimer = window.setTimeout(fetchSchools, 280);
    });
    schoolInput.addEventListener("focus", fetchSchools);
    document.addEventListener("click", (event) => {
      if (!schoolResults.contains(event.target) && event.target !== schoolInput) {
        closeSchoolResults();
      }
    });
  }

  function escapeHtml(value) {
    return String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#039;");
  }

  /* ---- Upload dropzone -------------------------------------------------- */
  const dropzone = $("[data-dropzone]");
  if (dropzone) {
    const fileInput = dropzone.querySelector('input[type="file"]');
    const fileName = dropzone.querySelector("[data-file-name]");
    if (fileInput) {
      fileInput.addEventListener("change", () => {
        if (fileInput.files && fileInput.files[0]) {
          const file = fileInput.files[0];
          if (fileName) {
            fileName.textContent = `${file.name} (${(file.size / 1024 / 1024).toFixed(2)} MB)`;
          }
          dropzone.classList.add("has-file");
        }
      });
      ["dragenter", "dragover"].forEach((eventName) => {
        dropzone.addEventListener(eventName, (event) => {
          event.preventDefault();
          dropzone.classList.add("is-dragover");
        });
      });
      ["dragleave", "drop"].forEach((eventName) => {
        dropzone.addEventListener(eventName, (event) => {
          event.preventDefault();
          dropzone.classList.remove("is-dragover");
        });
      });
    }
  }

  /* ---- Kind toggle ------------------------------------------------------ */
  const kindRadios = $$('input[name="kind"]');
  const paperOnly = $$("[data-paper-only]");
  function syncKind() {
    const selected = kindRadios.find((radio) => radio.checked);
    const isPaper = selected ? selected.value === "paper" : true;
    paperOnly.forEach((element) => {
      element.style.display = isPaper ? "" : "none";
    });
  }
  if (kindRadios.length) {
    kindRadios.forEach((radio) => radio.addEventListener("change", syncKind));
    syncKind();
  }

  /* ---- Filter auto submit ---------------------------------------------- */
  $$("[data-filter-form] select").forEach((select) => {
    select.addEventListener("change", () => select.form.submit());
  });

  /* ---- Copy link -------------------------------------------------------- */
  $$("[data-copy-link]").forEach((button) => {
    button.addEventListener("click", async () => {
      const text = button.dataset.copyText || window.location.href;
      try {
        await navigator.clipboard.writeText(text);
        const original = button.textContent;
        button.textContent = "✓ Link imecopy";
        window.setTimeout(() => (button.textContent = original), 1800);
      } catch (error) {
        window.prompt("Copy link hii:", text);
      }
    });
  });

  /* ---- Marking scheme polling ------------------------------------------ */
  const panel = $("#scheme-panel");
  if (panel) {
    const statusUrl = panel.dataset.schemeStatusUrl;
    const regenerateUrl = panel.dataset.schemeRegenerateUrl;
    const loading = panel.querySelector("[data-scheme-loading]");
    let attempts = 0;

    async function poll() {
      if (!statusUrl || attempts > 80) return;
      attempts += 1;
      try {
        const response = await fetch(statusUrl, { headers: { Accept: "application/json" } });
        if (!response.ok) return;
        const data = await response.json();
        if (data.status === "ready" || data.status === "failed") {
          window.location.reload();
          return;
        }
        const text = loading ? loading.querySelector("p") : null;
        if (text && data.chars) {
          text.textContent = `AI imesoma herufi ${data.chars.toLocaleString()} za mtihani. Inaendelea...`;
        }
        window.setTimeout(poll, 3000);
      } catch (error) {
        window.setTimeout(poll, 5000);
      }
    }

    if (loading) poll();

    $$("[data-scheme-regenerate]").forEach((button) => {
      button.addEventListener("click", async () => {
        if (!regenerateUrl) return;
        button.disabled = true;
        button.textContent = "Inaanza...";
        try {
          const response = await fetch(regenerateUrl, {
            method: "POST",
            headers: {
              "X-CSRFToken": getCookie("csrftoken"),
              Accept: "application/json",
            },
          });
          if (!response.ok) throw new Error("request failed");
          window.location.reload();
        } catch (error) {
          button.disabled = false;
          button.textContent = "Jaribu tena";
        }
      });
    });
  }

  /* ---- Subtle reveal ---------------------------------------------------- */
  if ("IntersectionObserver" in window) {
    const targets = $$(".subject-card, .resource-card, .step-card, .trust-card");
    if (targets.length && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      targets.forEach((target) => {
        target.style.opacity = "0";
        target.style.transform = "translateY(10px)";
        target.style.transition = "opacity .45s ease, transform .45s ease";
      });
      const observer = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.style.opacity = "1";
              entry.target.style.transform = "none";
              observer.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.08 }
      );
      targets.forEach((target) => observer.observe(target));
    }
  }
})();
