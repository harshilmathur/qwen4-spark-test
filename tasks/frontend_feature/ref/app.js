// Product catalogue. Later this comes from the API, for now it is a static list.
const PRODUCTS = [
  { id: 1, name: "Standing Desk", category: "Furniture", price: 349.0 },
  { id: 2, name: "Desk Lamp", category: "Electronics", price: 39.9 },
  { id: 3, name: "Ergonomic Chair", category: "Furniture", price: 219.5 },
  { id: 4, name: "Mechanical Keyboard", category: "Electronics", price: 89.0 },
  { id: 5, name: "Wireless Mouse", category: "Electronics", price: 24.99 },
  { id: 6, name: "Notebook A5", category: "Stationery", price: 4.5 },
  { id: 7, name: "Gel Pen Set", category: "Stationery", price: 7.25 },
  { id: 8, name: "Desk Organizer", category: "Stationery", price: 15.75 },
  { id: 9, name: "French Press", category: "Kitchen", price: 27.0 },
  { id: 10, name: "Coffee Grinder", category: "Kitchen", price: 45.5 },
  { id: 11, name: "Ceramic Mug", category: "Kitchen", price: 9.9 },
  { id: 12, name: "Electric Kettle", category: "Kitchen", price: 32.0 },
  { id: 13, name: "Monitor Arm", category: "Furniture", price: 64.0 },
  { id: 14, name: "Bookshelf", category: "Furniture", price: 129.0 },
  { id: 15, name: "USB-C Hub", category: "Electronics", price: 34.5 },
  { id: 16, name: "Webcam HD", category: "Electronics", price: 59.0 },
  { id: 17, name: "Sticky Notes", category: "Stationery", price: 3.2 },
  { id: 18, name: "Whiteboard", category: "Stationery", price: 42.0 },
  { id: 19, name: "Water Bottle", category: "Kitchen", price: 12.5 },
  { id: 20, name: "Footrest", category: "Furniture", price: 29.5 },
];

function formatPrice(value) {
  return "$" + value.toFixed(2);
}

function createProductElement(product) {
  const item = document.createElement("li");
  item.className = "product";
  item.dataset.id = String(product.id);

  const name = document.createElement("span");
  name.className = "product-name";
  name.textContent = product.name;

  const category = document.createElement("span");
  category.className = "product-category";
  category.textContent = product.category;

  const price = document.createElement("span");
  price.className = "product-price";
  price.textContent = formatPrice(product.price);

  item.appendChild(name);
  item.appendChild(category);
  item.appendChild(price);
  return item;
}

function renderProducts(products) {
  const list = document.getElementById("product-list");
  list.innerHTML = "";
  products.forEach(function (product) {
    list.appendChild(createProductElement(product));
  });

  const count = document.getElementById("count");
  count.textContent = products.length + (products.length === 1 ? " product" : " products");

  document.getElementById("empty").hidden = products.length > 0;
}

function getVisibleProducts() {
  const term = document.getElementById("search").value.trim().toLowerCase();
  const category = document.getElementById("category").value;
  const sort = document.getElementById("sort").value;

  const result = PRODUCTS.filter(function (product) {
    if (category && product.category !== category) {
      return false;
    }
    return product.name.toLowerCase().indexOf(term) !== -1;
  });

  if (sort === "asc") {
    result.sort(function (a, b) { return a.price - b.price; });
  } else if (sort === "desc") {
    result.sort(function (a, b) { return b.price - a.price; });
  }
  return result;
}

function update() {
  renderProducts(getVisibleProducts());
}

function fillCategories() {
  const select = document.getElementById("category");
  const seen = [];
  PRODUCTS.forEach(function (product) {
    if (seen.indexOf(product.category) === -1) {
      seen.push(product.category);
    }
  });
  seen.sort().forEach(function (name) {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = name;
    select.appendChild(option);
  });
}

// Theme. localStorage can throw (private mode, blocked storage): the page must still work.
const THEME_KEY = "corner-store-theme";

function readTheme() {
  try {
    return localStorage.getItem(THEME_KEY) === "dark" ? "dark" : "light";
  } catch (err) {
    return "light";
  }
}

function applyTheme(theme) {
  document.documentElement.classList.toggle("dark", theme === "dark");
  const button = document.getElementById("theme-toggle");
  button.textContent = theme === "dark" ? "Light mode" : "Dark mode";
  button.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
}

function toggleTheme() {
  const next = document.documentElement.classList.contains("dark") ? "light" : "dark";
  applyTheme(next);
  try {
    localStorage.setItem(THEME_KEY, next);
  } catch (err) {
    // Not saved; the toggle still works for this visit.
  }
}

document.addEventListener("DOMContentLoaded", function () {
  applyTheme(readTheme());
  fillCategories();
  document.getElementById("search").addEventListener("input", update);
  document.getElementById("category").addEventListener("change", update);
  document.getElementById("sort").addEventListener("change", update);
  document.getElementById("theme-toggle").addEventListener("click", toggleTheme);
  update();
});
