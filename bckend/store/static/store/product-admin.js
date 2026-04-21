(function () {
  function parseOverrideMap(raw) {
    var map = {};
    if (!raw) return map;
    raw.split(/[\n,;]+/).forEach(function (entry) {
      var item = entry.trim();
      if (!item || item.indexOf(":") < 0) return;
      var parts = item.split(":");
      var key = (parts[0] || "").trim();
      var amount = (parts.slice(1).join(":") || "").trim();
      if (!key || !amount) return;
      map[key] = amount;
    });
    return map;
  }

  function serializeOverrideMap(keys, map) {
    return keys
      .map(function (key) {
        var amount = (map[key] || "").trim();
        return amount ? key + ":" + amount : "";
      })
      .filter(Boolean)
      .join("\n");
  }

  function getCheckedValues(fieldName) {
    return Array.from(
      document.querySelectorAll("input[name='" + fieldName + "']:checked")
    ).map(function (input) {
      return input.value;
    });
  }

  function buildVariantKeys(materials, purchaseTypes) {
    if (!materials.length) return [];
    if (!purchaseTypes.length) return materials.slice();
    var keys = [];
    materials.forEach(function (material) {
      purchaseTypes.forEach(function (pieceType) {
        keys.push(material + "|" + pieceType);
      });
    });
    return keys;
  }

  function createMatrixShell(textarea) {
    var existing = document.getElementById("variant-price-matrix");
    if (existing) return existing;

    var wrapper = document.createElement("div");
    wrapper.id = "variant-price-matrix";
    wrapper.className = "ce-variant-matrix";
    textarea.parentNode.insertBefore(wrapper, textarea.nextSibling);
    return wrapper;
  }

  function renderVariantMatrix(textarea) {
    if (!textarea) return;
    var wrapper = createMatrixShell(textarea);
    var materials = getCheckedValues("available_materials");
    var pieceTypes = getCheckedValues("available_purchase_options");
    var keys = buildVariantKeys(materials, pieceTypes);
    var map = parseOverrideMap(textarea.value);

    if (!keys.length) {
      wrapper.innerHTML =
        "<p class='ce-variant-note'>Select materials first to generate a pricing matrix.</p>";
      return;
    }

    var heading =
      "<div class='ce-variant-head'><strong>Variant Price Matrix</strong><span>Enter price per combination. Raw field updates automatically.</span></div>";
    var tableHead =
      "<thead><tr><th>Variant Key</th><th>Price (USD)</th></tr></thead>";
    var rows = keys
      .map(function (key) {
        var safeKey = key.replace(/"/g, "&quot;");
        var value = (map[key] || "").replace(/"/g, "&quot;");
        return (
          "<tr>" +
          "<td><code>" +
          safeKey +
          "</code></td>" +
          "<td><input type='number' step='0.01' min='0' data-variant-key='" +
          safeKey +
          "' value='" +
          value +
          "' placeholder='0.00' /></td>" +
          "</tr>"
        );
      })
      .join("");

    wrapper.innerHTML =
      heading +
      "<table class='ce-variant-table'>" +
      tableHead +
      "<tbody>" +
      rows +
      "</tbody></table>";

    wrapper.querySelectorAll("input[data-variant-key]").forEach(function (input) {
      input.addEventListener("input", function () {
        var updated = parseOverrideMap(textarea.value);
        var key = input.getAttribute("data-variant-key");
        var value = (input.value || "").trim();
        if (value) {
          updated[key] = value;
        } else {
          delete updated[key];
        }
        textarea.value = serializeOverrideMap(keys, updated);
      });
    });
  }

  function toggleField(fieldName, show) {
    var selectors = [
      ".field-" + fieldName,
      "[class*='field-" + fieldName + "']",
    ];
    selectors.forEach(function (selector) {
      document.querySelectorAll(selector).forEach(function (row) {
        row.style.display = show ? "" : "none";
      });
    });
  }

  function updateVariantHelp(usesPieceType) {
    var help = document.querySelector(
      ".field-variant_price_overrides .help, [class*='field-variant_price_overrides'] .help"
    );
    if (!help) return;
    if (usesPieceType) {
      help.textContent =
        "Use exact material + piece prices, e.g. 14k_yellow_gold|single:650, 14k_yellow_gold|pair:1200.";
    } else {
      help.textContent =
        "Use one exact price per material, e.g. 14k_yellow_gold:650, 18k_yellow_gold:720.";
    }
  }

  function getCategoryConfig(categorySelect) {
    if (!categorySelect) return null;
    var option = categorySelect.options[categorySelect.selectedIndex];
    if (!option) return null;
    try {
      var raw = option.getAttribute("data-admin-config");
      return raw ? JSON.parse(raw) : null;
    } catch (err) {
      return null;
    }
  }

  function applyCategoryConfig(config) {
    if (!config) {
      toggleField("available_purchase_options", true);
      toggleField("purchase_option_price_adjustments", true);
      toggleField("available_sizes", true);
      toggleField("available_carats", true);
      return;
    }
    toggleField("available_purchase_options", !!config.uses_piece_type);
    toggleField("purchase_option_price_adjustments", !!config.uses_piece_type);
    toggleField("available_sizes", !!config.uses_size);
    toggleField("available_carats", !!config.uses_carat);
    updateVariantHelp(!!config.uses_piece_type);
  }

  function setup() {
    var categorySelect = document.getElementById("id_category_ref");
    var variantTextarea = document.getElementById("id_variant_price_overrides");
    var refreshMatrix = function () {
      renderVariantMatrix(variantTextarea);
    };

    if (!categorySelect) return;
    applyCategoryConfig(getCategoryConfig(categorySelect));
    refreshMatrix();
    categorySelect.addEventListener("change", function () {
      applyCategoryConfig(getCategoryConfig(categorySelect));
      refreshMatrix();
    });

    ["available_materials", "available_purchase_options"].forEach(function (fieldName) {
      document.querySelectorAll("input[name='" + fieldName + "']").forEach(function (input) {
        input.addEventListener("change", refreshMatrix);
      });
    });

    if (variantTextarea) {
      variantTextarea.addEventListener("blur", refreshMatrix);
    }
  }

  document.addEventListener("DOMContentLoaded", setup);
})();
