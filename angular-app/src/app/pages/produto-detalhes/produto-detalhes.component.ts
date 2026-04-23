import { Component, OnInit } from "@angular/core";
import { CommonModule } from "@angular/common";
import { RouterModule, ActivatedRoute } from "@angular/router";
import { ApiService, Produto } from "../../service/api.service";

@Component({
  selector: "app-produto-detalhes",
  standalone: true,
  imports: [CommonModule, RouterModule],
  templateUrl: "./produto-detalhes.component.html",
  styleUrls: ["./produto-detalhes.component.css"],
})
export class ProdutoDetalhesComponent implements OnInit {
  produto: Produto | null = null;
  loading = true;

  constructor(
    private apiService: ApiService,
    private route: ActivatedRoute
  ) {}

  ngOnInit() {
    const id = Number(this.route.snapshot.paramMap.get("id"));
    if (id) {
      this.apiService.getProduto(id).subscribe({
        next: (data) => {
          this.produto = data;
          this.loading = false;
        },
        error: (err) => {
          console.error("Erro ao carregar produto:", err);
          this.loading = false;
        },
      });
    }
  }

  formatarMoeda(valor: number): string {
    return new Intl.NumberFormat("pt-BR", {
      style: "currency",
      currency: "BRL",
    }).format(valor);
  }
}
