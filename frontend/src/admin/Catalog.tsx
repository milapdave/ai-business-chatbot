import { FormEvent, useState } from "react";
import type { AdminProps } from "./AdminApp";
import { get, send } from "./api";
import { ErrorNote, Modal, PageHeader, Tabs, useLoad } from "./ui";

type Service = { id: number; name: string; description: string; duration_minutes: number; price: number; active: boolean };
type Product = { id: number; sku: string; name: string; description: string; price: number; stock: number; active: boolean };

export function Catalog({ refreshKey }: AdminProps) {
  const [tab, setTab] = useState<"services" | "products">("services");
  const services = useLoad<{ services: Service[] }>(() => get("/services"), [refreshKey]);
  const products = useLoad<{ products: Product[] }>(() => get("/products"), [refreshKey]);
  const [editService, setEditService] = useState<Partial<Service> | null>(null);
  const [editProduct, setEditProduct] = useState<Partial<Product> | null>(null);

  return (
    <>
      <PageHeader title="Services & products" sub="What the assistant can book and sell. Changes apply to the chat immediately.">
        <button className="btn btn--primary" onClick={() => (tab === "services" ? setEditService({ active: true, duration_minutes: 30 }) : setEditProduct({ active: true, stock: 0 }))}>
          + Add {tab === "services" ? "service" : "product"}
        </button>
      </PageHeader>
      <div className="toolbar">
        <Tabs
          value={tab}
          onChange={setTab}
          options={[
            ["services", "Services"],
            ["products", "Products"],
          ]}
        />
      </div>

      <section className="panel panel--flush">
        <div className="table-scroll">
          {tab === "services" ? (
            <table className="table">
              <thead>
                <tr>
                  <th>Service</th>
                  <th className="num">Duration</th>
                  <th className="num">Price</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {services.data?.services.map((s) => (
                  <tr key={s.id} className={s.active ? "" : "is-dim"}>
                    <td>
                      <strong>{s.name}</strong>
                      <div className="muted small">{s.description}</div>
                    </td>
                    <td className="num">{s.duration_minutes} min</td>
                    <td className="num">${s.price.toFixed(2)}</td>
                    <td>{s.active ? <span className="badge badge--confirmed">Bookable</span> : <span className="badge badge--cancelled">Hidden</span>}</td>
                    <td className="num">
                      <button className="btn btn--sm btn--ghost" onClick={() => setEditService(s)}>
                        Edit
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <table className="table">
              <thead>
                <tr>
                  <th>Product</th>
                  <th>SKU</th>
                  <th className="num">Price</th>
                  <th className="num">In stock</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {products.data?.products.map((p) => (
                  <tr key={p.id} className={p.active ? "" : "is-dim"}>
                    <td>
                      <strong>{p.name}</strong>
                      <div className="muted small">{p.description}</div>
                    </td>
                    <td>
                      <code>{p.sku}</code>
                    </td>
                    <td className="num">${p.price.toFixed(2)}</td>
                    <td className={`num ${p.stock <= 5 ? "low-stock" : ""}`}>{p.stock <= 5 ? `⚠ ${p.stock}` : p.stock}</td>
                    <td>{p.active ? <span className="badge badge--confirmed">For sale</span> : <span className="badge badge--cancelled">Hidden</span>}</td>
                    <td className="num">
                      <button className="btn btn--sm btn--ghost" onClick={() => setEditProduct(p)}>
                        Edit
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      {editService && (
        <ServiceForm
          initial={editService}
          onClose={() => setEditService(null)}
          onSaved={() => {
            setEditService(null);
            services.reload();
          }}
        />
      )}
      {editProduct && (
        <ProductForm
          initial={editProduct}
          onClose={() => setEditProduct(null)}
          onSaved={() => {
            setEditProduct(null);
            products.reload();
          }}
        />
      )}
    </>
  );
}

function ServiceForm({ initial, onClose, onSaved }: { initial: Partial<Service>; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState({ name: "", description: "", duration_minutes: 30, price: 0, active: true, ...initial });
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await send(initial.id ? "PUT" : "POST", initial.id ? `/services/${initial.id}` : "/services", { ...f, price: Number(f.price), duration_minutes: Number(f.duration_minutes) });
      onSaved();
    } catch (err: any) {
      setError(err.message);
    }
  };
  return (
    <Modal title={initial.id ? `Edit ${initial.name}` : "New service"} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <label>
          Name
          <input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} required />
        </label>
        <label>
          Description
          <textarea rows={2} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />
        </label>
        <div className="form-row">
          <label>
            Duration (minutes)
            <input type="number" min={15} max={480} step={15} value={f.duration_minutes} onChange={(e) => setF({ ...f, duration_minutes: Number(e.target.value) })} required />
          </label>
          <label>
            Price ($)
            <input type="number" min={0} step="0.01" value={f.price} onChange={(e) => setF({ ...f, price: Number(e.target.value) })} required />
          </label>
        </div>
        <label className="check">
          <input type="checkbox" checked={f.active} onChange={(e) => setF({ ...f, active: e.target.checked })} /> Customers can book this service
        </label>
        <ErrorNote error={error} />
        <div className="form-actions">
          <button type="button" className="btn btn--ghost" onClick={onClose}>
            Close
          </button>
          <button className="btn btn--primary">Save</button>
        </div>
      </form>
    </Modal>
  );
}

function ProductForm({ initial, onClose, onSaved }: { initial: Partial<Product>; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState({ sku: "", name: "", description: "", price: 0, stock: 0, active: true, ...initial });
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await send(initial.id ? "PUT" : "POST", initial.id ? `/products/${initial.id}` : "/products", { ...f, price: Number(f.price), stock: Number(f.stock) });
      onSaved();
    } catch (err: any) {
      setError(err.message);
    }
  };
  return (
    <Modal title={initial.id ? `Edit ${initial.name}` : "New product"} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <div className="form-row">
          <label>
            Name
            <input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} required />
          </label>
          <label>
            SKU (code)
            <input value={f.sku} onChange={(e) => setF({ ...f, sku: e.target.value.toUpperCase() })} pattern="[A-Za-z0-9_-]+" required />
          </label>
        </div>
        <label>
          Description
          <textarea rows={2} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />
        </label>
        <div className="form-row">
          <label>
            Price ($)
            <input type="number" min={0} step="0.01" value={f.price} onChange={(e) => setF({ ...f, price: Number(e.target.value) })} required />
          </label>
          <label>
            In stock
            <input type="number" min={0} value={f.stock} onChange={(e) => setF({ ...f, stock: Number(e.target.value) })} required />
          </label>
        </div>
        <label className="check">
          <input type="checkbox" checked={f.active} onChange={(e) => setF({ ...f, active: e.target.checked })} /> Show this product to customers
        </label>
        <ErrorNote error={error} />
        <div className="form-actions">
          <button type="button" className="btn btn--ghost" onClick={onClose}>
            Close
          </button>
          <button className="btn btn--primary">Save</button>
        </div>
      </form>
    </Modal>
  );
}
