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

document.addEventListener("DOMContentLoaded", function () {
  renderProducts(PRODUCTS);
});
